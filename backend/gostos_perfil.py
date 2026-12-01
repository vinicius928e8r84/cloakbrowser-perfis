from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from . import database as db
from .listas_registro import TIPOS

ARQUIVO = "gostos.json"


def _arquivo(perfil_id: str) -> Path:
    return Path(db.user_data_dir_for(perfil_id)) / ARQUIVO


def ler(perfil_id: str) -> dict | None:
    try:
        dados = json.loads(_arquivo(perfil_id).read_text(encoding="utf-8"))
        gostos = [tipo for tipo in dados.get("gostos", []) if tipo in TIPOS]
        cidade = dados.get("cidade")
    except (OSError, ValueError, AttributeError):
        return None
    if not gostos:
        return None
    return {"gostos": gostos, "cidade": cidade if isinstance(cidade, str) and cidade.strip() else None}


def gravar(perfil_id: str, gostos: list[str], cidade: str | None) -> None:
    arquivo = _arquivo(perfil_id)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    quando = datetime.now(timezone.utc).isoformat(timespec="seconds")
    provisorio.write_text(json.dumps({"gostos": gostos, "cidade": cidade, "quando": quando}), encoding="utf-8")
    os.replace(provisorio, arquivo)
