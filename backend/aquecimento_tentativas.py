from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

from . import aquecimento_marca, servidor_routes
from . import database as db
from .browser_instance import browser_mgr
from .pasta_servidor import ID_DE_PERFIL

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

ARQUIVO = "aquecimento-tentativas.json"
ARQUIVO_PENDENTE = "aquecimento-tentativas-pendentes.json"
PASTA_NO_SERVIDOR = "comum/aquecimento-tentativas"


_trava_do_envio = threading.Lock()


def _arquivo(nome: str = ARQUIVO) -> Path:
    return db.DATA_DIR / nome


def _ler(nome: str = ARQUIVO) -> dict[str, str]:
    try:
        dados = json.loads(_arquivo(nome).read_text(encoding="utf-8"))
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
    except Exception:  # noqa: BLE001
        return None
    return dia if isinstance(dia, str) else None


def _guardar(nome: str, dados: dict[str, str]) -> None:
    arquivo = _arquivo(nome)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    provisorio.write_text(json.dumps(dados), encoding="utf-8")
    os.replace(provisorio, arquivo)


def registrar(perfil_id: str) -> None:
    hoje = aquecimento_marca.hoje().isoformat()
    _guardar(ARQUIVO, {**{perfil: dia for perfil, dia in _ler().items() if dia == hoje}, perfil_id: hoje})
    if ID_DE_PERFIL.match(perfil_id) and browser_mgr.emprestimo.ligado():
        with _trava_do_envio:
            _guardar(ARQUIVO_PENDENTE, {**{perfil: dia for perfil, dia in _ler(ARQUIVO_PENDENTE).items() if dia == hoje}, perfil_id: hoje})


def pendentes() -> dict[str, str]:
    return _ler(ARQUIVO_PENDENTE)


def enviar_pendentes() -> None:
    hoje = aquecimento_marca.hoje().isoformat()
    with _trava_do_envio:
        faltam = {perfil: dia for perfil, dia in _ler(ARQUIVO_PENDENTE).items() if dia == hoje and ID_DE_PERFIL.match(perfil)}
    if not faltam or not browser_mgr.emprestimo.ligado():
        return
    try:
        pasta = servidor_routes.criar_pasta_servidor()
        pasta.gravar_registros({_nome_no_servidor(perfil): json.dumps({"dia": dia}).encode() for perfil, dia in faltam.items()})
    except Exception as erro:  # noqa: BLE001
        logger.warning("Cronograma: não consegui avisar o outro Mac de %d tentativa(s); envio de novo na próxima abertura: %s", len(faltam), erro)
        return
    with _trava_do_envio:
        _guardar(ARQUIVO_PENDENTE, {perfil: dia for perfil, dia in _ler(ARQUIVO_PENDENTE).items() if faltam.get(perfil) != dia})
