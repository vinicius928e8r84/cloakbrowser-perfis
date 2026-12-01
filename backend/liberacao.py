from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException

from . import quando_em_portugues as q
from . import servidor_routes, versao_combinada
from .pasta_servidor import SemRestic, Trava

DESLIGADO = "O compartilhamento está desligado neste Mac."
USO_VAZIO = {"ligado": False, "trava": None, "perdida": None, "separadas": []}


def agora() -> datetime:
    return datetime.now().astimezone()


def exigir_ligado() -> None:
    if not versao_combinada.ligado():
        raise HTTPException(409, DESLIGADO)


def _mensagem_da_trava(trava: Trava) -> str:
    desde = q.ler_instante(trava.desde)
    if desde is None:
        return f"Com {trava.mac}"
    return f"Com {trava.mac} desde {q.hora(desde)} ({q.ha(desde, agora())})"


def _quando_forcou(texto: str | None) -> str:
    instante = q.ler_instante(texto)
    if instante is None:
        return ""
    dia = q.dia(instante, agora())
    prefixo = "" if dia == "hoje" else ("ontem " if dia == "ontem" else f"em {dia} ")
    return f" {prefixo}às {q.hora(instante)}"


def _perdida(pasta, perfil_id: str, minha: Trava | None, atual: Trava | None) -> dict | None:
    if minha is None:
        return None
    if atual is not None and (atual.mac, atual.desde) == (minha.mac, minha.desde):
        return None
    registro = next(
        (r for r in reversed(pasta.travas_antigas(perfil_id)) if r.get("trava") == {"mac": minha.mac, "desde": minha.desde}),
        {},
    )
    por = registro.get("forcada_por")
    quem = f" por {por}" if por else ""
    quando = _quando_forcou(registro.get("quando"))
    mensagem = (
        f"A trava deste perfil foi liberada à força{quem}{quando}. "
        "Ao fechar, o que você fizer vira uma versão separada."
    )
    return {"por": por, "quando": registro.get("quando"), "mensagem": mensagem}


def _separadas(pasta, perfil_id: str) -> list[dict]:
    try:
        achadas = pasta.versoes_separadas(perfil_id)
    except SemRestic:
        return []
    resposta = []
    for versao in achadas:
        instante = q.ler_instante(versao["quando"])
        de_quando = "" if instante is None else f", de {q.dia(instante, agora())} às {q.hora(instante)}"
        resposta.append({**versao, "mensagem": f"Há uma versão separada, de {versao['mac']}{de_quando}"})
    return resposta


def ler_uso(pasta, perfil_id: str, meu_mac: str, minha: Trava | None) -> dict:
    atual = pasta.ler_trava(perfil_id)
    trava = None
    if atual is not None:
        trava = {
            "mac": atual.mac,
            "desde": atual.desde,
            "deste_mac": atual.mac == meu_mac,
            "mensagem": _mensagem_da_trava(atual),
        }
    return {
        "ligado": True,
        "trava": trava,
        "perdida": _perdida(pasta, perfil_id, minha, atual),
        "separadas": _separadas(pasta, perfil_id),
    }

