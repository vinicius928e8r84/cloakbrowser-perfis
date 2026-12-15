import hashlib
import json
from tempfile import SpooledTemporaryFile
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from . import artifacts


def assinatura_zip(arquivo):
    entradas = {}
    with ZipFile(arquivo) as pasta:
        membros = pasta.infolist()
        if len(membros) > 10000 or sum(m.file_size for m in membros) > artifacts.MAX_ARTIFACT_BYTES:
            raise HTTPException(413, "A pasta excede o limite por anexo.")
        for membro in membros:
            partes = membro.filename.rstrip("/").split("/")
            if len(partes) > 64 or len(membro.filename) > 1024:
                raise HTTPException(422, "Caminho muito longo na pasta.")
            if any(not p or p in (".", "..") or "\\" in p or ":" in p for p in partes):
                raise HTTPException(422, "Caminho inválido na pasta.")
            for n in range(2, len(partes) + int(membro.is_dir())):
                entradas["/".join(partes[1:n]) + "/"] = ""
            if membro.is_dir():
                continue
            if len(partes) < 2:
                raise HTTPException(422, "Inclua a pasta raiz no ZIP.")
            with pasta.open(membro) as conteudo:
                entradas["/".join(partes[1:])] = hashlib.file_digest(conteudo, "sha256").hexdigest()
    return hashlib.sha256(json.dumps(entradas, sort_keys=True).encode()).hexdigest()


async def receber_pasta(request, salvar):
    with SpooledTemporaryFile(max_size=1024 * 1024) as copia:
        async for bloco in request.stream():
            if copia.tell() + len(bloco) > artifacts.MAX_ARTIFACT_BYTES:
                raise HTTPException(413, "O ZIP excede o limite por anexo.")
            copia.write(bloco)
        try:
            digest = await run_in_threadpool(assinatura_zip, copia)
        except (BadZipFile, NotImplementedError, RuntimeError, OSError) as erro:
            raise HTTPException(422, "Envie uma pasta em um arquivo ZIP válido.") from erro
        copia.seek(0)

        async def blocos():
            while bloco := copia.read(65536):
                yield bloco

        return await salvar(blocos(), "folder", lambda: digest)
