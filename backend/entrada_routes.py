from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import entrada
from .servidor_routes import _na_pasta_do_servidor
from .servidor_transporte import ErroDeTransporte

router = APIRouter()


class NomeDoMac(BaseModel):
    nome: str


def _conferir(funcao):
    try:
        return funcao()
    except entrada.ErroDeEntrada as erro:
        raise HTTPException(409, str(erro)) from erro


@router.get("/api/entrada")
async def ler_situacao():
    return await asyncio.to_thread(entrada.situacao)


@router.put("/api/entrada/nome")
async def gravar_nome(pedido: NomeDoMac):
    try:
        return {"nome_do_mac": entrada.gravar_nome(pedido.nome)}
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro


@router.post("/api/entrada/adiar")
async def adiar():
    entrada.gravar_estado(entrada.ADIADA)
    return await asyncio.to_thread(entrada.situacao)


@router.post("/api/entrada/senha")
async def juntar_senha():
    return await _na_pasta_do_servidor(lambda pasta: _conferir(lambda: entrada.juntar_senha(pasta)))


@router.get("/api/entrada/folha")
async def folha():
    return await asyncio.to_thread(_conferir, entrada.folha)


@router.get("/api/entrada/resumo")
async def resumo():
    def responde(pasta) -> bool:
        try:
            pasta.testar()
        except ErroDeTransporte:
            return False
        return True

    try:
        conectado = await _na_pasta_do_servidor(responde)
    except HTTPException:
        conectado = False
    return await asyncio.to_thread(entrada.resumo, conectado)


@router.post("/api/entrada/concluir")
async def concluir():
    return await asyncio.to_thread(_conferir, entrada.concluir)
