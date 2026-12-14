from __future__ import annotations

from fastapi import APIRouter, HTTPException

from . import catalogo, catalogo_fluxo

router = APIRouter()


@router.post("/api/catalogo/conferir")
async def conferir_catalogo():
    if not catalogo.ligado():
        return {"ligado": False, "servidor": False, "mensagem": None}
    try:
        await catalogo_fluxo.conferir(parar=catalogo_fluxo.parar_consultas_do_painel)
    except HTTPException as erro:
        return {"ligado": True, "servidor": False, "mensagem": str(erro.detail)}
    return {"ligado": True, "servidor": True, "mensagem": None}
