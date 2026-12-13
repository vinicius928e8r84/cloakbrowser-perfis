from __future__ import annotations

import hashlib
import hmac
import secrets

from .crm_erros import Invalido

TAMANHO_MINIMO = 10
_CUSTO = 2 ** 14
_BLOCO = 8
_PARALELO = 1
_TAMANHO = 32
_BYTES_DE_SAL = 16
_PREFIXO = "scrypt"


def conferir_forca(senha: str | None) -> None:
    if not isinstance(senha, str) or len(senha) < TAMANHO_MINIMO:
        raise Invalido(f"A senha precisa de pelo menos {TAMANHO_MINIMO} caracteres.")


def _derivar(senha: str, sal: bytes) -> bytes:
    return hashlib.scrypt(
        senha.encode("utf-8"),
        salt=sal,
        n=_CUSTO,
        r=_BLOCO,
        p=_PARALELO,
        dklen=_TAMANHO,
    )


def gerar_hash(senha: str) -> str:
    conferir_forca(senha)
    return hash_de_senha_validada(senha)


def hash_de_senha_validada(senha: str) -> str:
    sal = secrets.token_bytes(_BYTES_DE_SAL)
    return f"{_PREFIXO}${sal.hex()}${_derivar(senha, sal).hex()}"


def gerar_hash_aleatorio() -> str:
    return gerar_hash(secrets.token_urlsafe(32))


def conferir(senha: str | None, guardado: str | None) -> bool:
    if not senha or not guardado:
        return False
    partes = guardado.split("$")
    if len(partes) != 3 or partes[0] != _PREFIXO:
        return False
    try:
        sal = bytes.fromhex(partes[1])
    except ValueError:
        return False
    return hmac.compare_digest(_derivar(senha, sal).hex(), partes[2])
