from __future__ import annotations

import subprocess
import sys

SERVICO = "CloakBrowser Manager: senha do restic"
CONTA = "restic"
SERVICO_DA_IA = "CloakBrowser Manager: chave da IA"
CONTA_DA_IA = "anthropic"
NAO_ACHADO = 44
SEM_KEYCHAIN = "O Keychain só existe no Mac, então não consigo guardar a senha do restic aqui."


class SemChaveiro(RuntimeError):
    pass


def _rodar(argumentos: list[str]):
    if sys.platform != "darwin":
        raise SemChaveiro(SEM_KEYCHAIN)
    try:
        return subprocess.run(
            ["security", *argumentos],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as erro:
        raise SemChaveiro("Não consegui falar com o Keychain do Mac.") from erro


def ler_segredo(servico: str, conta: str, o_que: str) -> str | None:
    feito = _rodar(["find-generic-password", "-a", conta, "-s", servico, "-w"])
    if feito.returncode == NAO_ACHADO:
        return None
    if feito.returncode != 0:
        raise SemChaveiro(f"O Keychain não deixou ler {o_que}.")
    return feito.stdout.strip() or None


def gravar_segredo(servico: str, conta: str, segredo: str, o_que: str) -> None:
    feito = _rodar(["add-generic-password", "-U", "-a", conta, "-s", servico, "-w", segredo])
    if feito.returncode != 0:
        raise SemChaveiro(f"O Keychain não deixou guardar {o_que}.")


def ler_senha() -> str | None:
    return ler_segredo(SERVICO, CONTA, "a senha do restic")


def gravar_senha(senha: str) -> None:
    gravar_segredo(SERVICO, CONTA, senha, "a senha do restic")


def ler_chave_da_ia() -> str | None:
    return ler_segredo(SERVICO_DA_IA, CONTA_DA_IA, "a chave da IA")


def gravar_chave_da_ia(chave: str) -> None:
    gravar_segredo(SERVICO_DA_IA, CONTA_DA_IA, chave, "a chave da IA")
