from __future__ import annotations

import ipaddress
import shutil
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import aquecimento_marca
from . import database as db

MAXIMO_DE_SITES = 40
LINHAS_LIDAS = 400
CONSULTA = "SELECT url, title FROM urls WHERE hidden = 0 ORDER BY last_visit_time DESC LIMIT ?"


def _normal(url: str) -> str:
    partes = urlsplit(url.strip())
    return f"{partes.scheme.lower()}://{(partes.hostname or '').lower()}{partes.path.rstrip('/')}?{partes.query}"


def _site(url: str) -> str | None:
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        return None
    nome = partes.hostname.lower().removeprefix("www.")
    if nome == "localhost" or "." not in nome:
        return None
    try:
        ipaddress.ip_address(nome)
    except ValueError:
        return nome
    return None


def _linhas(perfil_id: str) -> list[tuple[str, str]]:
    origem = Path(db.user_data_dir_for(perfil_id)) / "Default" / "History"
    if not origem.is_file():
        return []
    with tempfile.TemporaryDirectory() as pasta:
        copia = Path(pasta) / "History"
        try:
            shutil.copyfile(origem, copia)
            conexao = sqlite3.connect(str(copia))
            try:
                return [(str(u or ""), str(t or "")) for u, t in conexao.execute(CONSULTA, (LINHAS_LIDAS,))]
            finally:
                conexao.close()
        except (OSError, sqlite3.Error):
            return []


def sites_visitados(perfil_id: str) -> list[dict]:
    do_aquecimento = {_normal(v["url"]) for v in aquecimento_marca.visitas(perfil_id) if isinstance(v.get("url"), str)}
    achados: dict[str, str] = {}
    for url, titulo in _linhas(perfil_id):
        site = _site(url)
        if site is None or _normal(url) in do_aquecimento or site in achados:
            continue
        achados[site] = titulo
        if len(achados) >= MAXIMO_DE_SITES:
            break
    return [{"site": site, "titulo": titulo} for site, titulo in achados.items()]
