from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .browser_instance import browser_mgr
from .emprestimo import NAO_ENVIOU

router = APIRouter()


@router.get("/api/profiles/{profile_id}/abertura")
async def ler_abertura(profile_id: str):
    return browser_mgr.emprestimo.andamento(profile_id) or {"etapa": None, "baixado": 0, "total": 0}


@router.post("/api/profiles/{profile_id}/abertura/cancelar")
async def cancelar_abertura(profile_id: str):
    return {"cancelado": browser_mgr.emprestimo.cancelar(profile_id)}


@router.get("/api/emprestimo")
async def ler_estado_do_emprestimo():
    return browser_mgr.emprestimo.estado()


@router.post("/api/profiles/{profile_id}/enviar-agora")
async def enviar_agora(profile_id: str):
    emprestimo = browser_mgr.emprestimo
    if profile_id not in emprestimo.pendentes():
        raise HTTPException(409, "Este perfil não está esperando envio.")
    if not await emprestimo.reenviar(profile_id):
        raise HTTPException(502, NAO_ENVIOU)
    return {"enviado": True}
