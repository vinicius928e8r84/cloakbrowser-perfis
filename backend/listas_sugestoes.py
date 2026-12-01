from __future__ import annotations

from importlib import import_module

PAISES = ("geral", "us", "br", "gb", "ca", "pt", "de", "fr", "es", "mx")
TIPO_DA_LETRA = {
    "n": "notícias",
    "c": "compras só olhando",
    "v": "vídeo",
    "r": "referência",
    "m": "clima e mapas",
    "e": "esportes",
    "h": "receitas e casa",
    "s": "serviços públicos",
    "a": "conteúdo adulto",
}


def _linhas(texto: str):
    for linha in texto.strip().splitlines():
        conteudo, letra = linha.rsplit(None, 1)
        yield conteudo, letra.rstrip("*"), letra.endswith("*")


def _lista_do_pais(codigo: str) -> dict:
    modulo = import_module(f"{__package__}.sugestoes.{codigo}")
    return {
        "sites": [{"texto": site, "tipo": TIPO_DA_LETRA[letra]} for site, letra, _ in _linhas(modulo.SITES)],
        "buscas": [
            {"texto": busca, "tipo": TIPO_DA_LETRA[letra], "com_cidade": com_cidade}
            for busca, letra, com_cidade in _linhas(modulo.BUSCAS)
        ],
    }


def sugestoes() -> dict:
    return {codigo: _lista_do_pais(codigo) for codigo in PAISES}
