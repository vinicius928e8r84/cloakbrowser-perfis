from __future__ import annotations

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
_perfis: dict[str, str] = {}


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
                _perfis[caminho] = nome
            else:
                _perfis.pop(caminho, None)
            _enviar()
    except Exception as erro:
        logger.warning("Falha ao exibir o nome do perfil na barra: %s", erro)
