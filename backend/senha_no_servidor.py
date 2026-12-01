from __future__ import annotations

from datetime import datetime, timezone

from . import chaveiro
from .entrada import SENHA
from .settings_store import load_settings, save_settings

CHAVE_AVISO = "aviso_senha_refeita"
AVISO = "A senha no servidor foi refeita a partir deste Mac."


def _lida(dados: bytes | None) -> str | None:
    if dados is None:
        return None
    try:
        texto = dados.decode("utf-8").strip()
    except UnicodeDecodeError:
        return None
    return texto or None


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def conferir_e_refazer(pasta) -> bool:
    try:
        local = chaveiro.ler_senha()
    except chaveiro.SemChaveiro:
        return False
    if local is None:
        return False
    dados = pasta.ler_registro(SENHA)
    no_servidor = _lida(dados)
    if no_servidor == local:
        return False
    abre = pasta.senha_abre_as_versoes()
    if abre is False:
        return False
    if abre is None and no_servidor is not None:
        return False
    momento = _agora()
    if dados is not None:
        guardado = f"{SENHA}.estragada-{momento.strftime('%Y%m%dT%H%M%SZ')}"
        pasta.gravar_registro(guardado, dados)
    pasta.gravar_registro(SENHA, local.encode("utf-8"))
    guardar_aviso(momento)
    return True


def guardar_aviso(momento: datetime) -> None:
    guardado = load_settings()
    guardado[CHAVE_AVISO] = momento.isoformat(timespec="seconds")
    save_settings(guardado)


def aviso_guardado() -> dict | None:
    quando = load_settings().get(CHAVE_AVISO)
    return {"mensagem": AVISO, "quando": quando} if quando else None


def dispensar_aviso() -> None:
    guardado = load_settings()
    if guardado.pop(CHAVE_AVISO, None) is not None:
        save_settings(guardado)
