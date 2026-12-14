from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import aquecimento, aquecimento_cronograma
from . import database as db

router = APIRouter()


class PedidoDeCronograma(BaseModel):
    tipo: Literal["novo", "manter"] | None = None


def _exigir_perfil(profile_id: str) -> None:
    if db.get_profile(profile_id) is None:
        raise HTTPException(404, "Perfil não encontrado.")


@router.get("/api/profiles/{profile_id}/aquecimento")
async def ler_aquecimento(profile_id: str):
    _exigir_perfil(profile_id)
    return aquecimento.estado(profile_id)


@router.post("/api/profiles/{profile_id}/aquecer")
async def aquecer(profile_id: str):
    return await aquecimento.iniciar(profile_id)


@router.post("/api/profiles/{profile_id}/aquecimento/mostrar")
async def mostrar_janela(profile_id: str):
    await aquecimento.mostrar_janela(profile_id)
    return {"aberta": True}


@router.post("/api/profiles/{profile_id}/aquecimento/parar")
async def parar_aquecimento(profile_id: str):
    _exigir_perfil(profile_id)
    return {"parado": aquecimento.parar(profile_id)}


@router.post("/api/profiles/{profile_id}/aquecimento/assumir")
async def assumir_aquecimento(profile_id: str):
    _exigir_perfil(profile_id)
    return {"assumido": aquecimento.assumir(profile_id)}


@router.put("/api/profiles/{profile_id}/aquecimento/cronograma")
async def definir_cronograma(profile_id: str, pedido: PedidoDeCronograma):
    await aquecimento_cronograma.definir(profile_id, pedido.tipo)
    return aquecimento.estado(profile_id)
