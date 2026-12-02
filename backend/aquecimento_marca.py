from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

from . import database as db

ARQUIVO = "aquecimento.json"
DIAS_PARA_AQUECER = 3
LIMITE_DE_VISITAS = 500


def hoje() -> date:
    return datetime.now().astimezone().date()


def _arquivo(perfil_id: str) -> Path:
    return Path(db.user_data_dir_for(perfil_id)) / ARQUIVO


def _ler(perfil_id: str) -> dict:
    try:
        dados = json.loads(_arquivo(perfil_id).read_text(encoding="utf-8"))
        dias = sorted({d for d in dados.get("dias", []) if isinstance(d, str)})
        visitas = [v for v in dados.get("visitas", []) if isinstance(v, dict)]
        return {"dias": dias, "visitas": visitas}
    except (OSError, ValueError, AttributeError):
        return {"dias": [], "visitas": []}


def _gravar(perfil_id: str, dados: dict) -> None:
    arquivo = _arquivo(perfil_id)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    provisorio.write_text(json.dumps(dados), encoding="utf-8")
    os.replace(provisorio, arquivo)


def _texto(dias: list[str]) -> str | None:
    if not dias:
        return None
    if len(dias) < DIAS_PARA_AQUECER:
        return f"Aquecendo: {len(dias)} de {DIAS_PARA_AQUECER} dias"
    ultimo = date.fromisoformat(dias[-1])
    return f"Aquecido: {len(dias)} dias, último em {ultimo:%d/%m}"


def marca(perfil_id: str) -> dict:
    dias = _ler(perfil_id)["dias"]
    return {
        "dias": len(dias),
        "ultimo": dias[-1] if dias else None,
        "aquecido": len(dias) >= DIAS_PARA_AQUECER,
        "texto": _texto(dias),
    }


def dias(perfil_id: str) -> list[str]:
    return _ler(perfil_id)["dias"]


def visitas(perfil_id: str) -> list[dict]:
    return _ler(perfil_id)["visitas"]


def registrar(perfil_id: str, urls: list[str]) -> dict:
    dados = _ler(perfil_id)
    dia = hoje().isoformat()
    dias = sorted({*dados["dias"], dia})
    novas = [{"url": url[:300], "dia": dia} for url in urls]
    _gravar(perfil_id, {"dias": dias, "visitas": [*dados["visitas"], *novas][-LIMITE_DE_VISITAS:]})
    return marca(perfil_id)
