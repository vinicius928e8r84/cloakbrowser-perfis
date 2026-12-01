from __future__ import annotations

import getpass
import subprocess
import sys

SO_NO_MAC = "A senha do Mac só pode ser conferida num Mac."
NAO_CONFERE = "A senha do Mac não confere."


class SenhaDoMacNaoConfere(PermissionError):
    pass


class SemComoConferir(RuntimeError):
    pass


def confere(senha: str) -> bool:
    if sys.platform != "darwin":
        raise SemComoConferir(SO_NO_MAC)
    try:
        feito = subprocess.run(
            ["dscl", ".", "-authonly", getpass.getuser(), senha],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as erro:
        raise SemComoConferir("Não consegui conferir a senha com o Mac.") from erro
    return feito.returncode == 0


def exigir(senha: str) -> None:
    if not senha or not confere(senha):
        raise SenhaDoMacNaoConfere(NAO_CONFERE)
