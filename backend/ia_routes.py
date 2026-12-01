from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import chave_da_ia

router = APIRouter()


class PedidoDaChave(BaseModel):
    chave: str


@router.get("/api/ia")
async def situacao_da_ia():
    return {"chave_guardada": await asyncio.to_thread(chave_da_ia.definida)}


@router.put("/api/ia/chave")
async def guardar_a_chave(pedido: PedidoDaChave):
    try:
        await asyncio.to_thread(chave_da_ia.guardar, pedido.chave)
    except chave_da_ia.ErroDaChave as erro:
        raise HTTPException(400, str(erro)) from None
    return {"chave_guardada": True}
