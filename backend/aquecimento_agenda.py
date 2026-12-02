from __future__ import annotations

import asyncio
import logging

from . import aquecimento_cronograma, aquecimento_tentativas, lote
from . import database as db
from .browser_instance import browser_mgr

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

INTERVALO_EM_SEGUNDOS = 900.0


def _devidos() -> list[str]:
    return [
        perfil["id"]
        for perfil in db.list_profiles()
        if not perfil.get("archived_at")
        and not browser_mgr.is_active(perfil["id"])
        and aquecimento_cronograma.motivo_para_nao_aquecer(perfil["id"]) is None
    ]


async def conferir() -> list[str]:
    ids = await asyncio.to_thread(_devidos)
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
