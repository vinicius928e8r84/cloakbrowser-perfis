from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from . import pastas_acesso, aquecimento_falhas, lote

router = APIRouter()


class PedidoDeLote(BaseModel):
    perfis: list[str]


@router.get("/api/aquecimento/lote")
async def ler_lote():
    return lote.estado()


@router.post("/api/aquecimento/lote")
async def aquecer_em_lote(pedido: PedidoDeLote, request: Request):
    pastas_acesso.conferir_perfis(request, pedido.perfis, "usar")
    return lote.iniciar(pedido.perfis)


@router.post("/api/aquecimento/lote/parar-depois")
async def parar_o_lote_depois():
    return lote.parar_depois()


@router.post("/api/aquecimento/lote/parar-agora")
async def parar_o_lote_agora():
    return lote.parar_agora()


@router.get("/api/aquecimento/frios")
async def perfis_nao_aquecidos(dias: int = lote.DIAS_SEM_AQUECER):
    return {"dias": dias, "perfis": lote.frios(dias)}


@router.get("/api/aquecimento/falhas")
async def sites_que_falham_muito():
    return {"sites": aquecimento_falhas.com_aviso()}
