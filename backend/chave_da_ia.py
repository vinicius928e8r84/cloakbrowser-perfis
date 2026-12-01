from __future__ import annotations

import logging

from fastapi import HTTPException

from . import chaveiro, servidor_routes, versao_combinada
from .servidor_transporte import ErroDeTransporte

logger = logging.getLogger("cloakbrowser.manager.ia")

REGISTRO = "comum/chave-da-ia"
TAMANHO_MINIMO = 20
TAMANHO_MAXIMO = 300

CHAVE_INVALIDA = (
    "Isso não parece uma chave da IA. Cole a chave inteira, sem espaços, do jeito que a Anthropic mostrou."
)
SEM_SERVIDOR = (
    "Não consegui falar com o servidor, então a chave da IA não foi guardada. "
    "Confira se a rede privada está ligada e tente de novo."
)
SEM_ONDE_GUARDAR = (
    "Não tenho onde guardar a chave da IA neste computador. "
    "O Keychain só existe no Mac e o compartilhamento está desligado."
)


class ErroDaChave(ValueError):
    pass


def validar(texto: str) -> str:
    chave = (texto or "").strip()
    if not (TAMANHO_MINIMO <= len(chave) <= TAMANHO_MAXIMO) or not chave.isascii() or not chave.isprintable():
        raise ErroDaChave(CHAVE_INVALIDA)
    if any(parte.isspace() for parte in chave):
        raise ErroDaChave(CHAVE_INVALIDA)
    return chave


def _do_chaveiro() -> str | None:
    try:
        return chaveiro.ler_chave_da_ia()
    except chaveiro.SemChaveiro:
        return None


def _do_servidor() -> str | None:
    try:
        dados = servidor_routes.criar_pasta_servidor().ler_registro(REGISTRO)
    except (HTTPException, ErroDeTransporte, OSError):
        return None
    if dados is None:
        return None
    try:
        return dados.decode("utf-8").strip() or None
    except UnicodeDecodeError:
        return None


def _guardar_no_chaveiro(chave: str) -> bool:
    try:
        chaveiro.gravar_chave_da_ia(chave)
    except chaveiro.SemChaveiro:
        return False
    return True


def obter() -> str | None:
    local = _do_chaveiro()
    if not versao_combinada.ligado():
        return local
    do_servidor = _do_servidor()
    if do_servidor is None:
        return local
    if do_servidor != local:
        _guardar_no_chaveiro(do_servidor)
    return do_servidor


def definida() -> bool:
    return obter() is not None


def guardar(texto: str) -> None:
    chave = validar(texto)
    compartilhando = versao_combinada.ligado()
    if compartilhando:
        try:
            servidor_routes.criar_pasta_servidor().gravar_registro(REGISTRO, chave.encode("utf-8"))
        except HTTPException as erro:
            raise ErroDaChave(str(erro.detail)) from None
        except (ErroDeTransporte, OSError):
            raise ErroDaChave(SEM_SERVIDOR) from None
    if not _guardar_no_chaveiro(chave) and not compartilhando:
        raise ErroDaChave(SEM_ONDE_GUARDAR)
