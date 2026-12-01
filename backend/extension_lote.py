from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import HTTPException
from pydantic import BaseModel

from . import catalogo_fluxo, extensions
from . import database as db
from .browser_instance import browser_mgr
from .emprestimo import EmUsoPorOutroMac

PULADO = "pulado"
FALHOU = "falhou"
FEITO_ABERTO = "Feito. Vale na próxima vez que você abrir este perfil."
FEITO_COM_TRAVA = "Pegou a trava, gravou, enviou e soltou."
FEITO_SEM_TRAVA = "Gravou."


class ResultadoNoPerfil(BaseModel):
    profile_id: str
    result: str
    mensagem: str
    mac: str | None = None
    extensao: dict | None = None


def _mensagem_de_feito(perfil_id: str) -> str:
    if browser_mgr.is_active(perfil_id):
        return FEITO_ABERTO
    return FEITO_COM_TRAVA if browser_mgr.emprestimo.ligado() else FEITO_SEM_TRAVA


async def _no_perfil(perfil_id: str, fazer: Callable[[dict], tuple[str, dict | None]]) -> ResultadoNoPerfil:
    mensagem = _mensagem_de_feito(perfil_id)
    try:
        async with catalogo_fluxo.com_trava(perfil_id):
            resultado, extensao = await asyncio.to_thread(fazer, db.get_profile(perfil_id))
    except EmUsoPorOutroMac as erro:
        quando = f" desde {erro.quando}" if erro.quando else ""
        return ResultadoNoPerfil(
            profile_id=perfil_id, result=PULADO, mensagem=f"Com {erro.mac}{quando}. Não mudou.", mac=erro.mac
        )
    except HTTPException as erro:
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=str(erro.detail))
    except extensions.ExtensionError as erro:
        return ResultadoNoPerfil(profile_id=perfil_id, result=FALHOU, mensagem=str(erro))
    return ResultadoNoPerfil(profile_id=perfil_id, result=resultado, mensagem=mensagem, extensao=extensao)


async def aplicar(
    profile_ids: list[str], fazer: Callable[[dict], tuple[str, dict | None]]
) -> list[ResultadoNoPerfil]:
    return [await _no_perfil(perfil_id, fazer) for perfil_id in dict.fromkeys(profile_ids)]
