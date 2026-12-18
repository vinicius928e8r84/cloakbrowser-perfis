from __future__ import annotations

import asyncio
import logging
from threading import Event

from . import aquecimento_cronograma, aquecimento_tentativas, lote
from . import database as db
from .browser_instance import browser_mgr

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

INTERVALO_EM_SEGUNDOS = 900.0


def _devidos(parar: Event) -> list[str]:
    ids = []
    for perfil in db.list_profiles():
        if parar.is_set():
            return []
        if perfil.get("archived_at") or browser_mgr.is_active(perfil["id"]):
            continue
        if aquecimento_cronograma.motivo_para_nao_aquecer(perfil["id"]) is None:
            ids.append(perfil["id"])
    return ids


async def conferir() -> list[str]:
    parar = Event()
    contexto = aquecimento_cronograma.cancelamento_consulta.set(parar)
    try:
        ids = await asyncio.to_thread(_devidos, parar)
    finally:
        parar.set()
        aquecimento_cronograma.cancelamento_consulta.reset(contexto)
    if ids:
        lote.iniciar(ids, agendado=True)
    await asyncio.to_thread(aquecimento_tentativas.enviar_pendentes)
    return ids


async def repetir(intervalo: float = INTERVALO_EM_SEGUNDOS) -> None:
    while True:
        try:
            await conferir()
        except Exception:
            logger.exception("Cronograma: não consegui conferir o aquecimento do dia")
        await asyncio.sleep(intervalo)
