from __future__ import annotations

import re
from urllib.parse import urlsplit

from . import historico_do_perfil

MAXIMO_DAS_NOTAS = 1000
MAXIMO_DO_TITULO = 100
MAXIMO_DA_ETIQUETA = 40
MAXIMO_DE_ETIQUETAS = 20
ENDERECO = re.compile(r"(?:[a-z][a-z0-9+.\-]*://|www\.)\S+", re.IGNORECASE)
EMAIL = re.compile(r"\S+@\S+\.\S+")
COMPRIDO = re.compile(r"\S{24,}")
SENSIVEL = re.compile(
    r"senha|password|passwd|\bpass\b|\bpwd\b|cookie|token|secret|segredo|api[ _-]?key|chave|credencia|"
    r"\bpin\b|\bcvv\b|\bcpf\b|\bcnpj\b|2fa|\botp\b|\bseed\b|\bproxy\b",
    re.IGNORECASE,
)


def _so_o_site(achado: re.Match) -> str:
    texto = achado.group(0)
    partes = urlsplit(texto if "://" in texto else f"//{texto}")
    return (partes.hostname or "").removeprefix("www.")


def limpar(texto: str | None, maximo: int) -> str:
    linhas = [linha for linha in (texto or "").splitlines() if not SENSIVEL.search(linha)]
    junto = " ".join(" ".join(linhas).split())
    junto = ENDERECO.sub(_so_o_site, junto)
    junto = COMPRIDO.sub("", EMAIL.sub("", junto))
    return " ".join(junto.split())[:maximo]


def montar(perfil: dict, sites: list[dict] | None = None) -> dict:
    achados = historico_do_perfil.sites_visitados(perfil["id"]) if sites is None else sites
    etiquetas = [limpar(t.get("tag"), MAXIMO_DA_ETIQUETA) for t in perfil.get("tags") or []]
    return {
        "nome": limpar(perfil.get("name"), MAXIMO_DA_ETIQUETA * 2),
        "notas": limpar(perfil.get("notes"), MAXIMO_DAS_NOTAS),
        "etiquetas": [e for e in etiquetas if e][:MAXIMO_DE_ETIQUETAS],
        "sites": [
            {"site": s["site"], "titulo": limpar(s.get("titulo"), MAXIMO_DO_TITULO)}
            for s in achados
        ],
    }
