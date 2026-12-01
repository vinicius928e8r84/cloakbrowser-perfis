from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from . import listas_comuns, listas_versoes

router = APIRouter()


class PedidoDeSalvar(BaseModel):
    versao: int
    listas: dict


class PedidoDeVoltar(BaseModel):
    versao: int


@router.get("/api/aquecimento/listas")
async def ler_listas():
    return await asyncio.to_thread(listas_comuns.conferir)


@router.put("/api/aquecimento/listas")
async def salvar_listas(pedido: PedidoDeSalvar):
    return await asyncio.to_thread(listas_comuns.salvar, pedido.versao, pedido.listas)


@router.get("/api/aquecimento/listas/versoes")
async def listar_versoes():
    return await asyncio.to_thread(listas_versoes.listar)


@router.post("/api/aquecimento/listas/versoes/{numero}/voltar")
async def voltar_a_versao(numero: int, pedido: PedidoDeVoltar):
    return await asyncio.to_thread(listas_versoes.voltar, numero, pedido.versao)
