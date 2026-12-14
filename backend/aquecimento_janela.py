from __future__ import annotations

import asyncio
import logging
import re
import sys

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

PRAZO_EM_SEGUNDOS = 3.0
BUNDLE = re.compile(r'"CFBundleIdentifier"\s*=\s*"([^"]+)"')


async def _executar(*comando: str) -> str | None:
    try:
        processo = await asyncio.create_subprocess_exec(
            *comando, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
        )
    except OSError as erro:
        logger.debug("Aquecimento: não rodei %s: %s", comando[0], erro)
        return None
    try:
        saida, _ = await asyncio.wait_for(processo.communicate(), PRAZO_EM_SEGUNDOS)
    except asyncio.TimeoutError:
        processo.kill()
        await processo.wait()
        return None
    return saida.decode(errors="replace") if processo.returncode == 0 else None


async def guardar_frente() -> str | None:
    if sys.platform != "darwin":
        return None
    quadro = await _executar("lsappinfo", "front")
    if not quadro or not quadro.strip():
        return None
    info = await _executar("lsappinfo", "info", "-only", "bundleid", quadro.strip())
    achado = BUNDLE.search(info or "")
    return achado.group(1) if achado else None


async def devolver_frente(programa: str | None) -> None:
    if programa:
        await _executar("open", "-b", programa)


async def aplicativo_do_perfil(porta: int):
    if sys.platform != "darwin":
        return None
    saida = await _executar("/usr/sbin/lsof", "-nP", "-a", f"-iTCP:{porta}", "-sTCP:LISTEN", "-t")
    pid = (saida or "").strip()
    if not pid.isdecimal():
        return None
    from AppKit import NSRunningApplication

    return NSRunningApplication.runningApplicationWithProcessIdentifier_(int(pid))
