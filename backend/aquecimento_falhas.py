from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from . import database as db

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

ARQUIVO = "aquecimento-falhas.json"
JANELA = 5
FALHAS_PARA_AVISAR = 3


def _arquivo() -> Path:
    return Path(db.DATA_DIR) / ARQUIVO


def _ler() -> dict[str, list[bool]]:
    try:
        dados = json.loads(_arquivo().read_text(encoding="utf-8"))
        return {
            str(site): [bool(r) for r in resultados][-JANELA:]
            for site, resultados in dados.items()
            if isinstance(resultados, list)
        }
    except (OSError, ValueError, AttributeError):
        return {}


def _chave(site: str) -> str:
    return site.strip().lower()


def registrar(site: str, funcionou: bool) -> None:
    dados = _ler()
    chave = _chave(site)
    dados[chave] = [*dados.get(chave, []), funcionou][-JANELA:]
    destino = _arquivo()
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        provisorio = destino.with_name(destino.name + ".novo")
        provisorio.write_text(json.dumps(dados), encoding="utf-8")
        os.replace(provisorio, destino)
    except OSError as erro:
        logger.warning("Aquecimento: não gravei o resultado do site %s: %s", site, erro)


def com_aviso() -> dict[str, dict[str, int]]:
    avisos = {}
    for site, resultados in _ler().items():
        falhas = resultados.count(False)
        if falhas >= FALHAS_PARA_AVISAR:
            avisos[site] = {"falhas": falhas, "de": len(resultados)}
    return avisos
