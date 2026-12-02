from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from . import aquecimento_marca, servidor_routes
from . import database as db
from .browser_instance import browser_mgr
from .pasta_servidor import ID_DE_PERFIL

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

ARQUIVO = "aquecimento-tentativas.json"
PASTA_NO_SERVIDOR = "comum/aquecimento-tentativas"


def _arquivo() -> Path:
    return db.DATA_DIR / ARQUIVO


def _ler() -> dict[str, str]:
    try:
        dados = json.loads(_arquivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def dia_daqui(perfil_id: str) -> str | None:
    dia = _ler().get(perfil_id)
    return dia if isinstance(dia, str) else None


def tentou_hoje(perfil_id: str) -> bool:
    return dia_daqui(perfil_id) == aquecimento_marca.hoje().isoformat()


def _nome_no_servidor(perfil_id: str) -> str:
    return f"{PASTA_NO_SERVIDOR}/{perfil_id}.json"


def dia_no_servidor(pasta, perfil_id: str) -> str | None:
    try:
        dia = json.loads(pasta.ler_registro(_nome_no_servidor(perfil_id)) or "").get("dia")
    except (ValueError, AttributeError):
        return None
    return dia if isinstance(dia, str) else None


def registrar(perfil_id: str) -> None:
    hoje = aquecimento_marca.hoje().isoformat()
    dados = {perfil: dia for perfil, dia in _ler().items() if dia == hoje}
    dados[perfil_id] = hoje
    arquivo = _arquivo()
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    provisorio.write_text(json.dumps(dados), encoding="utf-8")
    os.replace(provisorio, arquivo)


def avisar_o_outro_mac(perfil_id: str) -> None:
    if not browser_mgr.emprestimo.ligado() or not ID_DE_PERFIL.match(perfil_id):
        return
    try:
        pasta = servidor_routes.criar_pasta_servidor()
        dia = aquecimento_marca.hoje().isoformat()
        pasta.gravar_registro(_nome_no_servidor(perfil_id), json.dumps({"dia": dia}).encode())
    except Exception as erro:  # noqa: BLE001
        logger.warning("Cronograma: não consegui avisar o outro Mac da tentativa do perfil %s: %s", perfil_id, erro)
