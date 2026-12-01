from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from fastapi import HTTPException
from pydantic import BaseModel

from . import catalogo_fluxo, extensions, servidor_routes
from . import database as db
from .browser_instance import browser_mgr
from .emprestimo import EmUsoPorOutroMac

logger = logging.getLogger("cloakbrowser.manager.extension_lote")

PULADO = "pulado"
FALHOU = "falhou"
JA_TINHA = "ja_tinha"
SEM_MUDANCA = "Já tinha. Não mudou."
ARQUIVADO = "Este perfil está arquivado. Desarquive para usar. Não mudou."
INESPERADO = "Algo deu errado neste perfil e ele ficou sem a mudança. Tente de novo."
NAO_ENCONTRADO = "Perfil não encontrado. Não mudou."
FEITO_ABERTO = "Feito. Vale na próxima vez que você abrir este perfil."
FEITO_COM_TRAVA = "Pegou a trava, gravou, enviou e soltou."
FEITO_SEM_TRAVA = "Gravou."


class ResultadoNoPerfil(BaseModel):
    profile_id: str
    result: str
    mensagem: str
    mac: str | None = None
    extensao: dict | None = None


def _explicar(erro: Exception) -> str:
    try:
        return str(servidor_routes._traduzir(erro).detail)
    except Exception:  # noqa: BLE001
        return INESPERADO


class _NadaMudou(Exception):
    pass


def _recusa(perfil_id: str) -> str | None:
    perfil = db.get_profile(perfil_id)
    if not perfil:
        return NAO_ENCONTRADO
    return ARQUIVADO if perfil.get("archived_at") else None


def _mensagem_de_feito(perfil_id: str) -> str:
    if browser_mgr.is_active(perfil_id):
        return FEITO_ABERTO
    return FEITO_COM_TRAVA if browser_mgr.emprestimo.ligado() else FEITO_SEM_TRAVA


async def _no_perfil(perfil_id: str, fazer: Callable[[dict], tuple[str, dict | None]]) -> ResultadoNoPerfil:
    recusa = _recusa(perfil_id)
    if recusa:
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=recusa)
    mensagem = _mensagem_de_feito(perfil_id)
    try:
        async with catalogo_fluxo.com_trava(perfil_id):
            resultado, extensao = await asyncio.to_thread(fazer, db.get_profile(perfil_id))
            if resultado == JA_TINHA:
                raise _NadaMudou
    except _NadaMudou:
        return ResultadoNoPerfil(profile_id=perfil_id, result=JA_TINHA, mensagem=SEM_MUDANCA)
    except EmUsoPorOutroMac as erro:
        quando = f" desde {erro.quando}" if erro.quando else ""
        return ResultadoNoPerfil(
            profile_id=perfil_id, result=PULADO, mensagem=f"Com {erro.mac}{quando}. Não mudou.", mac=erro.mac
        )
    except HTTPException as erro:
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=str(erro.detail))
    except extensions.ExtensionError as erro:
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=str(erro))
    except Exception as erro:  # noqa: BLE001
        logger.warning("Perfil %s: a extensão não foi aplicada: %s", perfil_id, erro)
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=_explicar(erro))
    return ResultadoNoPerfil(profile_id=perfil_id, result=resultado, mensagem=mensagem, extensao=extensao)


async def aplicar(
    profile_ids: list[str], fazer: Callable[[dict], tuple[str, dict | None]]
) -> list[ResultadoNoPerfil]:
    return [await _no_perfil(perfil_id, fazer) for perfil_id in dict.fromkeys(profile_ids)]
