from __future__ import annotations

from fastapi import APIRouter, HTTPException

from . import aquecimento
from . import database as db

router = APIRouter()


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


@router.post("/api/profiles/{profile_id}/aquecimento/parar")
async def parar_aquecimento(profile_id: str):
    _exigir_perfil(profile_id)
    return {"parado": aquecimento.parar(profile_id)}


@router.post("/api/profiles/{profile_id}/aquecimento/assumir")
async def assumir_aquecimento(profile_id: str):
    _exigir_perfil(profile_id)
    return {"assumido": aquecimento.assumir(profile_id)}
