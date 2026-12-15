from hashlib import sha256
from tempfile import SpooledTemporaryFile
from urllib.parse import quote, unquote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from starlette.background import BackgroundTask

from . import artifacts, database, pasta_anexos
from .cloud_pastas import assinatura_zip, receber_pasta
from .cloud_acoes import Conta
from .cloud_api import conta_de_acoes
from .cloud_perfis import Editavel, Perfil
from .profile_file_routes import ArtifactRename, rename_attachment_entry, rename_profile_file
from .profile_file_upload import _content_length, _store_profile_file, _upload_content_type

router = APIRouter(prefix="/cloud-api/v1/perfis", dependencies=[Depends(conta_de_acoes)])


def metadados(anexo):
    return anexo.model_dump(include={"id", "name", "size", "kind", "state"})


@router.post("/{id}/arquivos", status_code=201)
async def anexar(perfil: Editavel, pessoa: Conta, request: Request):
    nome = request.headers.get("x-file-name")
    if not nome:
        raise HTTPException(400, "Informe o nome do anexo em X-File-Name.")
    nome = artifacts.safe_filename(unquote(nome))
    digest = sha256()

    async def blocos():
        async for bloco in request.stream():
            digest.update(bloco)
            yield bloco

    async def salvar(stream, kind, assinatura):
        return await _store_profile_file(perfil["id"], nome, stream, _content_length(request),
                                         kind, _upload_content_type(request, nome),
                                         cloud_origin=lambda: (pessoa["id"], assinatura()))

    if request.headers.get("x-attachment-kind") == "folder":
        if not nome.lower().endswith(".zip"):
            raise HTTPException(422, "Envie a pasta em um ZIP.")
        anexo = await receber_pasta(request, salvar)
    else:
        anexo = await salvar(blocos(), "upload", digest.hexdigest)
    return metadados(anexo)


@router.patch("/{id}/arquivos/{arquivo}")
async def renomear(perfil: Editavel, arquivo: str, pedido: ArtifactRename):
    return metadados(await rename_profile_file(perfil["id"], arquivo, pedido))


@router.patch("/{id}/arquivos/{pasta}/itens")
async def renomear_item(perfil: Editavel, pasta: str, path: str, pedido: ArtifactRename):
    return await rename_attachment_entry(perfil["id"], pasta, path, pedido)


@router.get("/{id}/arquivos/{arquivo}/conteudo")
def conteudo(perfil: Perfil, arquivo: str, pessoa: Conta, previa: bool = False):
    with database.get_db() as conn:
        item = conn.execute("""SELECT a.name, a.kind, c.digest FROM artifacts a JOIN anexos_cloud c ON c.artifact_id=a.id
            WHERE a.id=? AND a.profile_id=? AND c.pessoa_id=? AND a.state='ready'""",
                            (arquivo, perfil["id"], pessoa["id"])).fetchone()
    if not item:
        raise HTTPException(404, "Anexo enviado por esta conta não encontrado.")
    caminho = artifacts.artifact_path(perfil["id"], arquivo, item["name"])
    if caminho.is_symlink():
        raise HTTPException(404, "Anexo não encontrado.")
    if item["kind"] == "folder":
        if previa:
            raise HTTPException(422, "Use a listagem de itens para visualizar a pasta.")
        if not caminho.is_dir():
            raise HTTPException(404, "Pasta não encontrada.")
        try:
            temp, zipado = pasta_anexos.zip_da_pasta(caminho, item["name"], artifacts.MAX_ARTIFACT_BYTES)
        except artifacts.ArtifactTooLarge as erro:
            raise HTTPException(413, "A pasta excede o limite por anexo.") from erro
        try:
            if assinatura_zip(zipado) != item["digest"]:
                raise HTTPException(409, "O conteúdo da pasta foi alterado após o envio.")
            return FileResponse(zipado, filename=item["name"] + ".zip", media_type="application/zip",
                                headers={"Cache-Control": "no-store"}, background=BackgroundTask(temp.cleanup))
        except BaseException:
            temp.cleanup()
            raise
    if not caminho.is_file():
        raise HTTPException(404, "Arquivo não encontrado.")
    copia = SpooledTemporaryFile(max_size=1024 * 1024)
    try:
        digest = sha256()
        with caminho.open("rb") as origem:
            while bloco := origem.read(65536):
                if copia.tell() + len(bloco) > artifacts.MAX_ARTIFACT_BYTES:
                    raise HTTPException(413, "Anexo excede o limite.")
                digest.update(bloco)
                copia.write(bloco)
        if digest.hexdigest() != item["digest"]:
            raise HTTPException(409, "O conteúdo do anexo foi alterado após o envio.")
        copia.seek(0)
        modo = "inline" if previa else "attachment"
        return StreamingResponse(iter(lambda: copia.read(65536), b""),
            media_type="text/plain" if previa else "application/octet-stream",
            headers={"Content-Disposition": f"{modo}; filename*=UTF-8''{quote(item['name'], safe='')}",
                     "Cache-Control": "no-store", "Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff"},
            background=BackgroundTask(copia.close))
    except FileNotFoundError:
        copia.close()
        raise HTTPException(404, "Arquivo não encontrado.") from None
    except BaseException:
        copia.close()
        raise
