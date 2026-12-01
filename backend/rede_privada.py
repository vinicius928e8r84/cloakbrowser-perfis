from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CLIENTE_DO_APP_NO_MAC = "/Applications/Tailscale.app/Contents/MacOS/Tailscale"

FORA_DA_REDE = "fora_da_rede"
SERVIDOR_SEM_RESPOSTA = "servidor_sem_resposta"
TUDO_CERTO = "ok"

MENSAGENS = {
    FORA_DA_REDE: "Este Mac não está na rede privada. Entre nela primeiro e tente de novo.",
    SERVIDOR_SEM_RESPOSTA: (
        "O servidor não respondeu. Confira se ele está ligado e na rede privada e tente de novo."
    ),
    TUDO_CERTO: "Tudo certo: este Mac fala com o servidor pela rede privada.",
}


def ler_status_do_tailscale(executar=subprocess.run) -> dict | None:
    candidatos = [shutil.which("tailscale"), CLIENTE_DO_APP_NO_MAC]
    for executavel in filter(None, candidatos):
        if not os.path.exists(executavel):
            continue
        try:
            feito = executar(
                [executavel, "status", "--json"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            status = json.loads(feito.stdout)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            continue
        if isinstance(status, dict):
            return status
    return None


def na_rede(status: dict | None) -> bool:
    return bool(status) and status.get("BackendState") == "Running"


def _nomes_do_par(par: dict) -> set[str]:
    dns = (par.get("DNSName") or "").rstrip(".")
    nomes = {par.get("HostName") or "", dns, dns.split(".")[0]}
    nomes.update(par.get("TailscaleIPs") or [])
    return {nome.lower() for nome in nomes if nome}


def achar_servidor(status: dict, endereco: str) -> dict | None:
    for par in (status.get("Peer") or {}).values():
        if endereco.lower() in _nomes_do_par(par):
            return par
    return None


def servidor_responde(par: dict | None) -> bool:
    return bool(par) and bool(par.get("Online")) and bool(par.get("sshHostKeys"))


def linhas_do_known_hosts(par: dict, endereco: str) -> list[str]:
    nomes = {endereco, *(par.get("TailscaleIPs") or [])}
    if par.get("HostName"):
        nomes.add(par["HostName"])
    if par.get("DNSName"):
        nomes.add(par["DNSName"].rstrip("."))
    lista = ",".join(sorted(nomes))
    return [f"{lista} {chave.strip()}" for chave in par["sshHostKeys"]]


def gravar_known_hosts(caminho: Path, linhas: list[str]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor, provisorio = tempfile.mkstemp(dir=str(caminho.parent), suffix=".tmp")
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
            arquivo.write("\n".join(linhas) + "\n")
        os.replace(provisorio, caminho)
    except BaseException:
        try:
            os.unlink(provisorio)
        except OSError:
            pass
        raise
