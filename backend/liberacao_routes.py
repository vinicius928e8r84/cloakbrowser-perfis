from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import liberacao, servidor_routes
from .browser_instance import browser_mgr
from .pasta_servidor import Trava
from .servidor_routes import _na_pasta_do_servidor

router = APIRouter()

COM_O_PERFIL = "Este Mac está com o perfil. Feche o perfil em vez de forçar a liberação."


class TravaVista(BaseModel):
    mac: str
    desde: str


@router.get("/api/profiles/{profile_id}/uso")
async def ler_uso(profile_id: str):
    if not liberacao.versao_combinada.ligado():
        return liberacao.USO_VAZIO
    mac = servidor_routes.nome_deste_mac()
    minha = browser_mgr.emprestimo.minha_trava(profile_id)
    return await _na_pasta_do_servidor(lambda pasta: liberacao.ler_uso(pasta, profile_id, mac, minha))


@router.post("/api/profiles/{profile_id}/forcar-liberacao")
async def forcar_liberacao(profile_id: str, vista: TravaVista):
    liberacao.exigir_ligado()
    if browser_mgr.emprestimo.minha_trava(profile_id) is not None:
        raise HTTPException(409, COM_O_PERFIL)
    mac = servidor_routes.nome_deste_mac()
    await _na_pasta_do_servidor(
        lambda pasta: pasta.forcar_liberacao(profile_id, mac, Trava(vista.mac, vista.desde))
    )
    return {"ok": True}


@router.post("/api/profiles/{profile_id}/versoes-separadas/{versao}/usar")
async def usar_versao_separada(profile_id: str, versao: str):
    liberacao.exigir_ligado()
    await browser_mgr.emprestimo.usar_versao(profile_id, versao)
    return {"ok": True}


@router.post("/api/profiles/{profile_id}/versoes-separadas/{versao}/deixar")
async def deixar_versao_separada(profile_id: str, versao: str):
    liberacao.exigir_ligado()
    mac = servidor_routes.nome_deste_mac()
    await _na_pasta_do_servidor(lambda pasta: pasta.escolher_separada(profile_id, versao, "deixada", mac))
    return {"ok": True}
