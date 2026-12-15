from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from .browser_instance import browser_mgr
from .profile_file_helpers import _require_profile
from .saude_conexao import ler_aba

router = APIRouter(prefix="/api/profiles/{profile_id}/saude")


class Pedido(BaseModel):
    acao: Literal["iniciar", "parar", "ler"]
    minutos: Literal[15, 60, 360, 1440] = 15


def _sessao(profile_id, response):
    response.headers["Cache-Control"] = "no-store"
    _require_profile(profile_id, writable=True)
    sessao = browser_mgr.running.get(profile_id)
    if not sessao:
        raise HTTPException(409, "Abra o perfil para acompanhar esta sessão.")
    return sessao


@router.get("")
async def resumo(profile_id: str, response: Response):
    return _sessao(profile_id, response).saude.resumo()


@router.post("")
async def executar(profile_id: str, pedido: Pedido, response: Response):
    sessao = _sessao(profile_id, response)
    monitor = sessao.saude
    if pedido.acao == "iniciar":
        if not monitor.iniciar(pedido.minutos):
            raise HTTPException(409, "Já há uma medição ativa ou a sessão não usa proxy.")
    elif pedido.acao == "parar":
        await monitor.parar()
    else:
        leitura = await ler_aba(sessao.context)
        if not leitura:
            raise HTTPException(409, "Abra uma única aba em https://ipleak.net/ neste perfil e aguarde o teste.")
        monitor.leitura = leitura
    return monitor.resumo()
