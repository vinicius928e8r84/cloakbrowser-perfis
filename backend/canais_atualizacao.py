from __future__ import annotations

import re
import sys
from dataclasses import asdict, dataclass

import httpx

from . import atualizacao_release as release
from .settings_store import load_settings, save_settings

OBRIGATORIA = "[obrigatoria]"


def distribuido() -> bool:
    from .runtime import bundle_dir

    return bool(getattr(sys, "frozen", False) or (sys.platform == "linux" and (bundle_dir() / "backend/version.txt").is_file()))


def beta() -> bool:
    return load_settings().get("clocap_beta") is True


def guardar_beta(valor: bool) -> None:
    dados = load_settings()
    dados["clocap_beta"] = valor
    save_settings(dados)


@dataclass(frozen=True)
class Oferta:
    versao: str
    notas: str
    obrigatoria: bool
    url: str
    beta: bool

    def dados(self):
        return asdict(self)


def consultar(cliente: httpx.Client, aceitar_beta: bool, plataforma: str) -> Oferta | None:
    dados = release._pedir(cliente, f"{release.API}?per_page=100").json()
    candidatos = []
    for item in dados:
        tag = str(item.get("tag_name", ""))
        versao = tag.removeprefix("v")
        teste = "-teste." in versao
        if not tag.startswith("v") or not release.versao_valida(versao) or item.get("draft"):
            continue
        if teste != bool(item.get("prerelease")) or (teste and not aceitar_beta):
            continue
        nome = {
            "darwin": f"CloakBrowser-Manager-{tag}-universal.dmg",
            "win32": f"CloakBrowser-Manager-{versao}-setup.exe",
            "linux": f"Clocap-{versao}-linux.tar.gz",
        }.get(plataforma)
        arquivos = {a.get("name") for a in item.get("assets") or []}
        if not nome or not {nome, "SHA256SUMS"} <= arquivos:
            continue
        notas = str(item.get("body") or "").strip()
        obrigatoria = notas.startswith(OBRIGATORIA)
        url = f"https://github.com/{release.REPOSITORIO}/releases/download/{tag}/{nome}"
        candidatos.append(Oferta(versao, notas.removeprefix(OBRIGATORIA).strip()[:1500], obrigatoria, url, teste))
    return max(candidatos, key=lambda o: release.ordem(o.versao), default=None)


def vinicius() -> dict:
    base = f"https://github.com/{release.VINICIUS}/commits/main"
    with httpx.Client() as cliente:
        url = f"https://api.github.com/repos/{release.VINICIUS}/commits?sha=main&per_page=5"
        dados = release._pedir(cliente, url).json()
    if not isinstance(dados, list) or not dados or not re.fullmatch(r"[a-f0-9]{40}", dados[0].get("sha", "")):
        raise release.AtualizacaoRecusada("Não há mudanças disponíveis no canal do Vinicius.")
    notas = [str(item.get("commit", {}).get("message", "")).partition("\n")[0][:240] for item in dados]
    return {"versao": dados[0]["sha"][:8], "notas": "\n".join(notas), "url": base}
