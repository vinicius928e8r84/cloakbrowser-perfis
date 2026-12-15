from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import ValidationError

from . import catalogo_fluxo, database, informacoes_usuario_routes as dados, profile_file_routes
from .cloud_perfis import Editavel

router = APIRouter(prefix="/cloud-api/v1/perfis")
_edicao_dos_campos = Lock()


@router.delete("/{id}", status_code=204)
async def arquivar(perfil: Editavel):
    from .profile_routes import archive_profile

    await archive_profile(perfil["id"])
    return Response(status_code=204)


@router.delete("/{id}/tags/{tag}", status_code=204)
async def remover_tag(perfil: Editavel, tag: str):
    pid = perfil["id"]
    async with catalogo_fluxo.com_trava(pid):
        with database.get_db() as conn, conn:
            removida = conn.execute("DELETE FROM profile_tags WHERE profile_id=? AND tag=?", (pid, tag))
            if not removida.rowcount:
                raise HTTPException(404, "Etiqueta não encontrada.")
            conn.execute("UPDATE profiles SET updated_at=? WHERE id=?", (database._now(), pid))
    return Response(status_code=204)


@router.delete("/{id}/arquivos/{arquivo}")
async def remover_anexo(perfil: Editavel, arquivo: str):
    return await profile_file_routes.delete_profile_file(perfil["id"], arquivo, recoverable=True)


@router.delete("/{id}/arquivos/{pasta}/itens")
async def remover_item(perfil: Editavel, pasta: str, path: str):
    return await profile_file_routes.trash_attachment_entry(perfil["id"], pasta, path)


def caminho_dos_dados(secao, partes):
    campo = partes[0]
    if secao == "logins" and campo in dados.Logins.model_fields:
        return ["logins", *partes]
    if secao == "usuario" and len(partes) == 1 and campo in dados.DadosUsuario.model_fields:
        return partes
    if secao == "loja" and campo in {"nome_conexao", "formato_conexao", "configuracao"}:
        return ["store_generation" if campo == "configuracao" else campo, *partes[1:]]
    raise HTTPException(404, "Campo não encontrado.")


def remover_campo(objeto, partes):
    for indice, parte in enumerate(partes):
        chave = parte
        if isinstance(objeto, list):
            chave = next((i for i, item in enumerate(objeto) if isinstance(item, dict) and item.get("id") == parte), None)
            if chave is None:
                raise HTTPException(404, "Item não encontrado.")
        elif not isinstance(objeto, dict) or chave not in objeto:
            raise HTTPException(404, "Campo não encontrado.")
        if indice == len(partes) - 1:
            del objeto[chave]
        else:
            objeto = objeto[chave]


@router.delete("/{id}/{secao}/{campo:path}", status_code=204)
def remover_informacao(perfil: Editavel, secao: Literal["usuario", "logins", "loja"], campo: str, request: Request):
    partes = caminho_dos_dados(secao, campo.split("/"))
    with _edicao_dos_campos:
        conta = dados.conta_local(perfil["id"], request)
        atual = dados.carregar(perfil["id"], request).model_dump(exclude_none=True)
        remover_campo(atual, partes)
        try:
            novo = dados.InformacoesUsuario.model_validate(atual)
        except ValidationError:
            raise HTTPException(422, "Este campo é obrigatório. Remova o item que contém o campo.") from None
        dados.salvar(conta, novo)
    return Response(status_code=204)
