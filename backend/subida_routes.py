from __future__ import annotations

from fastapi import APIRouter

from .browser_instance import browser_mgr

router = APIRouter()


@router.get("/api/subida")
async def ler_subida():
    return browser_mgr.emprestimo.subida.estado()
