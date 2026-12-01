from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from . import listas_comuns

router = APIRouter()


class PedidoDeSalvar(BaseModel):
    versao: int
    listas: dict


@router.get("/api/aquecimento/listas")
async def ler_listas():
    return await asyncio.to_thread(listas_comuns.conferir)


@router.put("/api/aquecimento/listas")
async def salvar_listas(pedido: PedidoDeSalvar):
    return await asyncio.to_thread(listas_comuns.salvar, pedido.versao, pedido.listas)
