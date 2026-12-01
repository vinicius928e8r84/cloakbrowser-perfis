from __future__ import annotations

import re
from pathlib import Path

from . import database as db

CHAVE_ENDERECO = "servidor_endereco"
CHAVE_CONTA = "servidor_conta"
ENDERECO_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,252}$")
CONTA_VALIDA = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}$")


def ler(guardado: dict) -> dict:
    return {
        "endereco": guardado.get(CHAVE_ENDERECO) or "",
        "conta": guardado.get(CHAVE_CONTA) or "",
    }


def gravar(guardado: dict, endereco: str | None, conta: str | None) -> None:
    if endereco is not None:
        _gravar_campo(guardado, CHAVE_ENDERECO, endereco.strip(), ENDERECO_VALIDO, "O endereço do servidor")
    if conta is not None:
        _gravar_campo(guardado, CHAVE_CONTA, conta.strip(), CONTA_VALIDA, "A conta de arquivos")


def _gravar_campo(guardado: dict, chave: str, valor: str, regra, nome: str) -> None:
    if not valor:
        guardado.pop(chave, None)
        return
    if not regra.match(valor):
        raise ValueError(f"{nome} tem caracteres que não posso usar. Confira e tente de novo.")
    guardado[chave] = valor


def completa(guardado: dict) -> bool:
    atual = ler(guardado)
    return bool(atual["endereco"] and atual["conta"])


def pasta_do_servidor() -> Path:
    return Path(db.DATA_DIR) / "servidor"


def arquivo_known_hosts() -> Path:
    return pasta_do_servidor() / "known_hosts"
