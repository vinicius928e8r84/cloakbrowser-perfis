from __future__ import annotations

import subprocess
import sys

SERVICO = "CloakBrowser Manager: senha do restic"
CONTA = "restic"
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


def ler_senha() -> str | None:
    feito = _rodar(["find-generic-password", "-a", CONTA, "-s", SERVICO, "-w"])
    if feito.returncode == NAO_ACHADO:
        return None
    if feito.returncode != 0:
        raise SemChaveiro("O Keychain não deixou ler a senha do restic.")
    return feito.stdout.strip() or None


def gravar_senha(senha: str) -> None:
    feito = _rodar(["add-generic-password", "-U", "-a", CONTA, "-s", SERVICO, "-w", senha])
    if feito.returncode != 0:
        raise SemChaveiro("O Keychain não deixou guardar a senha do restic.")
