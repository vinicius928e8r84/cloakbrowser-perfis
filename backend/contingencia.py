from __future__ import annotations

import re
import sqlite3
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


def nome_no_banco(
    conn: sqlite3.Connection, categoria: Categoria, agora: str, *, reservar: bool = False,
) -> str:
    instante = datetime.fromisoformat(agora)
    dia = instante.astimezone(FUSO).date().isoformat()
    anterior = conn.execute(
        "SELECT ultimo_numero FROM contingencia_sequencias WHERE categoria = ? AND dia = ?",
        (categoria, dia),
    ).fetchone()
    nomes = conn.execute("SELECT name, created_at FROM profiles")
    nome = proximo_nome(categoria, nomes, instante, anterior[0] if anterior else 0)
    if reservar:
        conn.execute("""
            INSERT INTO contingencia_sequencias (categoria, dia, ultimo_numero) VALUES (?, ?, ?)
            ON CONFLICT(categoria, dia) DO UPDATE SET ultimo_numero = excluded.ultimo_numero
        """, (categoria, dia, int(nome.rsplit("#", 1)[-1])))
    return nome
