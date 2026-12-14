from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

Categoria = Literal["shopify", "stripe", "facebook", "tiktok", "google"]

try:
    FUSO = ZoneInfo("America/Fortaleza")
except ZoneInfoNotFoundError:
    FUSO = timezone(timedelta(hours=-3), "America/Fortaleza")


def proximo_nome(
    categoria: Categoria, perfis: Iterable[tuple[str, str]], agora: datetime, ultimo_usado: int = 0,
) -> str:
    dia = agora.astimezone(FUSO).date()
    prefixo = f"[{categoria.upper()}] - [{dia:%d/%m}] - #"
    padrao = re.compile(rf"{re.escape(prefixo)}([0-9]+)", re.IGNORECASE)
    ocupados: set[int] = set()
    maior = ultimo_usado
    for nome, criado_em in perfis:
        resultado = padrao.fullmatch(nome.strip())
        if not resultado:
            continue
        numero = int(resultado[1])
        ocupados.add(numero)
        try:
            criacao = datetime.fromisoformat(criado_em)
            if criacao.tzinfo is None:
                criacao = criacao.replace(tzinfo=timezone.utc)
            if criacao.astimezone(FUSO).date() == dia:
                maior = max(maior, numero)
        except ValueError:
            continue
    numero = maior + 1
    while numero in ocupados:
        numero += 1
    return f"{prefixo}{numero:02d}"
