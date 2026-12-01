from __future__ import annotations

import json
import os
from pathlib import Path

from . import aquecimento_marca
from . import database as db

ARQUIVO = "aquecimento-tentativas.json"


def _arquivo() -> Path:
    return db.DATA_DIR / ARQUIVO


def _ler() -> dict[str, str]:
    try:
        dados = json.loads(_arquivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def tentou_hoje(perfil_id: str) -> bool:
    return _ler().get(perfil_id) == aquecimento_marca.hoje().isoformat()


def registrar(perfil_id: str) -> None:
    hoje = aquecimento_marca.hoje().isoformat()
    dados = {perfil: dia for perfil, dia in _ler().items() if dia == hoje}
    dados[perfil_id] = hoje
    arquivo = _arquivo()
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    provisorio.write_text(json.dumps(dados), encoding="utf-8")
    os.replace(provisorio, arquivo)
