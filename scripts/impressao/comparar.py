from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import inventario

USO = (
    "Compara dois inventários (gerados por scripts.impressao.coletar) item por item. "
    "Sai com 0 quando todos os itens, fora os informativos, têm o mesmo hash; com 1 quando algum difere."
)
LIMITE_DO_VALOR = 90


def _curto(valor: Any) -> str:
    texto = valor if isinstance(valor, str) else inventario.json_canonico(valor)
    return texto if len(texto) <= LIMITE_DO_VALOR else texto[: LIMITE_DO_VALOR - 1] + "…"


def relatorio(a: dict, b: dict) -> tuple[list[str], bool]:
    comparacao = inventario.comparar(a, b)
    linhas = [f"A = {a['rotulo']}   B = {b['rotulo']}", ""]
    for linha in comparacao:
        marca = "igual    " if linha["igual"] else ("difere   " if not linha["informativo"] else "difere (informativo)")
        linhas.append(f"{marca} {linha['item']}")
        for chave, valor_a, valor_b in linha["diferencas"]:
            linhas.append(f"           {chave or '(valor)'}: A={_curto(valor_a)}  B={_curto(valor_b)}")
    zerado = inventario.zerado(comparacao)
    diferentes = [linha["item"] for linha in comparacao if not linha["igual"] and not linha["informativo"]]
    linhas += ["", "DIFF ZERADO: todos os itens têm o mesmo hash." if zerado else f"DIFERE em: {', '.join(diferentes)}"]
    return linhas, zerado


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=USO)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    args = parser.parse_args(argv)
    linhas, zerado = relatorio(*(json.loads(p.read_text(encoding="utf-8")) for p in (args.a, args.b)))
    print("\n".join(linhas))
    return 0 if zerado else 1


if __name__ == "__main__":
    sys.exit(main())
