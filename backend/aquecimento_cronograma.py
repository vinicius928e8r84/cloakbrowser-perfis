from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from contextvars import ContextVar
from pathlib import Path
from threading import Event

from fastapi import HTTPException

from . import aquecimento_marca, aquecimento_tentativas, servidor_routes
from . import database as db
from .browser_instance import browser_mgr

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

ARQUIVO = "aquecimento-cronograma.json"
NOVO = "novo"
MANTER = "manter"
TIPOS = (NOVO, MANTER)
VALIDADE_DO_SERVIDOR = 3600.0
JA_AQUECEU = "Este perfil já foi aquecido hoje, então o cronograma não aquece de novo."
JA_TENTOU = "O aquecimento de hoje deste perfil já foi tentado, então o cronograma só tenta de novo amanhã."
JA_AQUECIDO = "Este perfil já está aquecido, então o cronograma de perfil novo terminou."
SEM_CRONOGRAMA = "Este perfil não tem cronograma de aquecimento."
ARQUIVADO = "Este perfil está arquivado, então não tem cronograma."
TIPO_INVALIDO = "O cronograma é \"novo\" (perfil novo), \"manter\" (manter aquecido) ou vazio (sem cronograma)."

_do_servidor: dict[str, tuple[float, dict | None]] = {}


def _arquivo(perfil_id: str) -> Path:
    return Path(db.user_data_dir_for(perfil_id)) / ARQUIVO


def _tipo_de(texto: str | None) -> str | None:
    try:
        tipo = json.loads(texto or "").get("tipo")
    except (ValueError, AttributeError):
        return None
    return tipo if tipo in TIPOS else None


def _dias_de(texto: str | None) -> list[str]:
    try:
        return sorted({d for d in json.loads(texto or "").get("dias", []) if isinstance(d, str)})
    except (ValueError, AttributeError, TypeError):
        return []


def _ler_local(caminho: Path) -> str | None:
    try:
        return caminho.read_text(encoding="utf-8")
    except OSError:
        return None


def tipo(perfil_id: str) -> str | None:
    return _tipo_de(_ler_local(_arquivo(perfil_id)))


def gravar(perfil_id: str, novo: str | None) -> None:
    arquivo = _arquivo(perfil_id)
    if novo is None:
        arquivo.unlink(missing_ok=True)
        return
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    provisorio.write_text(json.dumps({"tipo": novo}), encoding="utf-8")
    os.replace(provisorio, arquivo)


def _ler_no_servidor(pasta, perfil_id: str, versao: str, nome: str) -> str | None:
    try:
        return pasta.ler_arquivo(perfil_id, versao, f"/profiles/{perfil_id}/{nome}").decode("utf-8")
    except Exception:  # noqa: BLE001
        return None


cancelamento_consulta: ContextVar[Event | None] = ContextVar('cancelamento_consulta', default=None)


def _verificar_cancelamento():
    parar = cancelamento_consulta.get()
    if parar and parar.is_set():
        raise asyncio.CancelledError


def _consultar_servidor(perfil_id: str) -> dict | None:
    _verificar_cancelamento()
    try:
        pasta = servidor_routes.criar_pasta_servidor()
        versoes = pasta.versoes_normais(perfil_id)
    except Exception as erro:  # noqa: BLE001
        logger.warning("Cronograma: não consegui olhar o servidor para o perfil %s: %s", perfil_id, erro)
        return None
    if not versoes:
        return None
    versao = versoes[-1]["versao"]
    _verificar_cancelamento()
    tipo_remoto = _tipo_de(_ler_no_servidor(pasta, perfil_id, versao, ARQUIVO))
    _verificar_cancelamento()
    dias = _dias_de(_ler_no_servidor(pasta, perfil_id, versao, aquecimento_marca.ARQUIVO))
    _verificar_cancelamento()
    return {
        "tipo": tipo_remoto,
        "dias": dias,
        "tentativa": aquecimento_tentativas.dia_no_servidor(pasta, perfil_id),
    }


def _no_servidor(perfil_id: str, fresco: bool) -> dict | None:
    guardado = _do_servidor.get(perfil_id)
    if guardado is not None and not fresco and time.monotonic() - guardado[0] < VALIDADE_DO_SERVIDOR:
        return guardado[1]
    dados = _consultar_servidor(perfil_id)
    _verificar_cancelamento()
    _do_servidor[perfil_id] = (time.monotonic(), dados)
    return dados


def _mudancas_so_aqui(perfil_id: str) -> bool:
    emprestimo = browser_mgr.emprestimo
    return emprestimo.minha_trava(perfil_id) is not None or perfil_id in emprestimo.pendentes()


def situacao(perfil_id: str, *, fresco: bool = False) -> dict:
    local = {"tipo": tipo(perfil_id), "dias": aquecimento_marca.dias(perfil_id), "tentativa": aquecimento_tentativas.dia_daqui(perfil_id)}
    if not browser_mgr.emprestimo.ligado() or _mudancas_so_aqui(perfil_id):
        return local
    servidor = _no_servidor(perfil_id, fresco)
    if servidor is None:
        return local
    tentativas = [dia for dia in (local["tentativa"], servidor.get("tentativa")) if dia]
    return {
        "tipo": servidor["tipo"],
        "dias": sorted({*local["dias"], *servidor["dias"]}),
        "tentativa": max(tentativas, default=None),
    }


def motivo_para_nao_aquecer(perfil_id: str, *, fresco: bool = False) -> str | None:
    perfil = db.get_profile(perfil_id)
    if perfil is None or perfil.get("archived_at"):
        return ARQUIVADO
    if aquecimento_tentativas.tentou_hoje(perfil_id):
        return JA_TENTOU
    aqui = aquecimento_marca.dias(perfil_id)
    if aqui and aqui[-1] >= aquecimento_marca.hoje().isoformat():
        return JA_AQUECEU
    atual = situacao(perfil_id, fresco=fresco)
    if atual["tipo"] is None:
        return SEM_CRONOGRAMA
    if atual["dias"] and atual["dias"][-1] >= aquecimento_marca.hoje().isoformat():
        return JA_AQUECEU
    if atual["tentativa"] == aquecimento_marca.hoje().isoformat():
        return JA_TENTOU
    if atual["tipo"] == NOVO and len(atual["dias"]) >= aquecimento_marca.DIAS_PARA_AQUECER:
        return JA_AQUECIDO
    return None


async def definir(perfil_id: str, novo: str | None) -> None:
    perfil = db.get_profile(perfil_id)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado.")
    if perfil.get("archived_at"):
        raise HTTPException(409, ARQUIVADO)
    if novo is not None and novo not in TIPOS:
        raise HTTPException(400, TIPO_INVALIDO)
    if browser_mgr.is_active(perfil_id):
        await asyncio.to_thread(gravar, perfil_id, novo)
    else:
        emprestimo = browser_mgr.emprestimo
        await emprestimo.pegar_e_baixar(perfil)
        try:
            await asyncio.to_thread(gravar, perfil_id, novo)
        finally:
            await emprestimo.enviar_e_soltar(perfil_id)
    _do_servidor.pop(perfil_id, None)
