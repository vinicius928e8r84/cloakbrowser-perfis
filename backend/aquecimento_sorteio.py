from __future__ import annotations

import random

from . import listas_sugestoes

MENOS_SITES = 5
MAIS_SITES = 8
LISTA_VAZIA = (
    "A lista de aquecimento está vazia. Adicione sites em Configurações › Aquecimento "
    "e tente de novo."
)


def _sites(listas: dict, pais: str) -> list[dict]:
    return (listas.get(pais) or {}).get("sites") or []


def escolher_lista(listas: dict | None, pais: str | None) -> list[dict]:
    listas = listas or listas_sugestoes.sugestoes()
    do_pais = _sites(listas, (pais or "").lower())
    return do_pais or _sites(listas, "geral")


def sortear(itens: list[dict], sorteio: random.Random) -> tuple[list[str], list[str]]:
    textos = [item["texto"] for item in itens]
    sorteio.shuffle(textos)
    quantos = min(sorteio.randint(MENOS_SITES, MAIS_SITES), len(textos))
    return textos[:quantos], textos[quantos:]


def url_do_site(texto: str) -> str:
    return texto if texto.startswith(("http://", "https://")) else f"https://{texto}"
