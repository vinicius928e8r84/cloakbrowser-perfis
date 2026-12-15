from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import subprocess
import sys
import threading

from .runtime import bundle_dir

logger = logging.getLogger("cloakbrowser.manager.barra")
_lock = threading.Lock()
_processo = None
_perfis: dict[str, tuple[str, int | None]] = {}


def largura_marca(executavel, paginas):
    marca = {"Google Chrome for Testing": 146, "Chromium": 98, "Google Chrome": 82}
    largura = marca.get(Path(executavel).name, 0)
    if not largura or not paginas:
        return 0
    internas = ("chrome://settings/", "chrome://history/", "chrome://downloads/",
                "chrome://extensions/", "chrome://bookmarks/", "chrome://version/")
    com_marca = sum(pagina.url.startswith(internas) for pagina in paginas)
    if com_marca == len(paginas):
        return largura
    if com_marca and largura == 146:
        return None
    return 0


async def acompanhar(contexto, executavel):
    caminho = str(Path(executavel).resolve())
    ultima = 0

    def publicar(largura):
        with _lock:
            if caminho in _perfis and ultima == largura:
                _perfis[caminho] = (_perfis[caminho][0], largura)
                _enviar()

    async def atualizar(*_):
        nonlocal ultima
        largura = largura_marca(executavel, contexto.pages)
        if largura != ultima:
            ultima = largura
            try:
                await asyncio.to_thread(publicar, largura)
            except (OSError, ValueError) as erro:
                logger.warning("Falha ao reposicionar a etiqueta: %s", erro)

    def observar(pagina):
        pagina.on("framenavigated", atualizar)
        pagina.on("close", atualizar)

    async def nova(pagina):
        observar(pagina)
        await atualizar()

    contexto.on("page", nova)
    for pagina in contexto.pages:
        observar(pagina)
    await atualizar()


def _comando():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--barra-perfil"]
    return [sys.executable, "-m", "backend.barra_mac"]


def _enviar():
    global _processo
    if _processo is not None and _processo.poll() is not None:
        _processo = None
    if not _perfis:
        if _processo:
            _processo.stdin.close()
            threading.Thread(target=_processo.wait, daemon=True).start()
            _processo = None
        return
    if not _processo:
        _processo = subprocess.Popen(
            _comando(), cwd=bundle_dir(), stdin=subprocess.PIPE, start_new_session=True,
        )
    _processo.stdin.write(json.dumps(_perfis).encode() + b"\n")
    _processo.stdin.flush()


def registrar(executavel: str | Path, nome: str | None):
    if sys.platform != "darwin":
        return
    try:
        caminho = str(Path(executavel).resolve())
        with _lock:
            if nome:
                _perfis[caminho] = (nome, 0)
            else:
                _perfis.pop(caminho, None)
            _enviar()
    except Exception as erro:
        logger.warning("Falha ao exibir o nome do perfil na barra: %s", erro)
