from __future__ import annotations

from fastapi import APIRouter

from .browser_instance import browser_mgr

router = APIRouter()


@router.get("/api/profiles/{profile_id}/abertura")
async def ler_abertura(profile_id: str):
    return browser_mgr.emprestimo.andamento(profile_id) or {"etapa": None, "baixado": 0, "total": 0}


@router.post("/api/profiles/{profile_id}/abertura/cancelar")
async def cancelar_abertura(profile_id: str):
    return {"cancelado": browser_mgr.emprestimo.cancelar(profile_id)}
