from __future__ import annotations

SUGESTOES: dict = {"geral": {"sites": [], "buscas": []}}


def sugestoes() -> dict:
    return {pais: {tipo: [dict(item) for item in itens] for tipo, itens in listas.items()} for pais, listas in SUGESTOES.items()}
