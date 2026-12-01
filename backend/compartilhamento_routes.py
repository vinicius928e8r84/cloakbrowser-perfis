from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import entrada, macs_do_compartilhamento, senha_do_mac, senha_no_servidor, servidor_routes, versao_combinada
from .servidor_restic import ErroRestic
from .servidor_routes import _na_pasta_do_servidor
from .settings_store import load_settings

logger = logging.getLogger("cloakbrowser.manager.compartilhamento")
router = APIRouter()

LIMITE_DO_DISCO = 80


class PedidoDaFolha(BaseModel):
    senha_do_mac: str


def _aviso_do_disco(percentual: int | None) -> str | None:
    if percentual is None or percentual <= LIMITE_DO_DISCO:
        return None
    return (
        f"O disco do servidor está com {percentual}% de uso. "
        "Libere espaço antes que os perfis parem de subir."
    )


def _refazer_a_senha(pasta) -> None:
    try:
        senha_no_servidor.conferir_e_refazer(pasta)
    except ErroRestic:
        logger.warning("Não consegui conferir a senha do restic no servidor.", exc_info=True)


def _conferir_no_servidor(pasta) -> dict:
    estado = entrada.estado_guardado(load_settings())
    if estado == entrada.CONCLUIDA:
        macs_do_compartilhamento.registrar(
            pasta, servidor_routes.nome_deste_mac(), servidor_routes.ler_status_da_rede()
        )
    _refazer_a_senha(pasta)
    percentual = pasta.uso_do_disco()
    return {
        "macs": macs_do_compartilhamento.listar(pasta),
        "disco": {"percentual": percentual, "aviso": _aviso_do_disco(percentual)},
    }


def _sem_servidor(motivo: str) -> dict:
    return {"macs": [], "disco": None, "motivo": motivo}


@router.post("/api/compartilhamento/conferir")
async def conferir():
    if not versao_combinada.ligado():
        return {"ligado": False}
    base = {
        "ligado": True,
        "servidor": True,
        "filevault": await asyncio.to_thread(entrada.filevault),
        "senha_refeita": senha_no_servidor.aviso_guardado(),
    }
    try:
        base.update(await _na_pasta_do_servidor(_conferir_no_servidor))
    except HTTPException as erro:
        return {**base, "servidor": False, **_sem_servidor(str(erro.detail))}
    base["senha_refeita"] = senha_no_servidor.aviso_guardado()
    return base


@router.delete("/api/compartilhamento/aviso-da-senha")
async def dispensar_aviso_da_senha():
    senha_no_servidor.dispensar_aviso()
    return {"ok": True}


@router.post("/api/compartilhamento/macs/{mac_id}/tirar")
async def tirar_um_mac(mac_id: str):
    try:
        return await _na_pasta_do_servidor(lambda pasta: macs_do_compartilhamento.tirar(pasta, mac_id))
    except macs_do_compartilhamento.MacDesconhecido as erro:
        raise HTTPException(404, str(erro)) from erro
    except macs_do_compartilhamento.MacProprio as erro:
        raise HTTPException(409, str(erro)) from erro


@router.post("/api/compartilhamento/folha")
async def imprimir_a_folha(pedido: PedidoDaFolha):
    def montar() -> dict:
        try:
            senha_do_mac.exigir(pedido.senha_do_mac)
        except senha_do_mac.SenhaDoMacNaoConfere as erro:
            raise HTTPException(403, str(erro)) from erro
        except senha_do_mac.SemComoConferir as erro:
            raise HTTPException(409, str(erro)) from erro
        try:
            return entrada.folha()
        except entrada.ErroDeEntrada as erro:
            raise HTTPException(409, str(erro)) from erro

    return await asyncio.to_thread(montar)
