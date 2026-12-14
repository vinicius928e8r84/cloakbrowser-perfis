from __future__ import annotations

import asyncio
import logging

from . import database as db
from .emprestimo import EmUsoPorOutroMac

logger = logging.getLogger("cloakbrowser.manager.abrir_sozinho")


async def abrir_perfis(gerente) -> None:
    await gerente.emprestimo.varrer()
    perfis = [p for p in db.list_profiles() if p.get("auto_launch") and not p["archived_at"]]
    if not perfis:
        logger.info("No profiles configured for auto-launch")
        return
    logger.info("Auto-launching %d profile(s)...", len(perfis))
    for perfil in perfis:
        try:
            sessao = await asyncio.wait_for(gerente.launch(perfil), timeout=60)
            sessao.aberta_por_automacao = True
            logger.info("Auto-launched profile %s (%s)", perfil["name"], perfil["id"])
        except EmUsoPorOutroMac as erro:
            gerente.emprestimo.avisos.append(f"Não abri {perfil['name']}: está com {erro.mac}.")
            logger.warning("Auto-launch skipped for profile %s (%s): %s", perfil["name"], perfil["id"], erro.detail)
        except Exception as exc:
            logger.error("Auto-launch failed for profile %s (%s): %s", perfil["name"], perfil["id"], exc)
    logger.info("Auto-launch complete: %d running", len(gerente.running))
