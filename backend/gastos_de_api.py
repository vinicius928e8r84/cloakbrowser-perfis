from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from sqlite3 import Error

from . import database

_conta = ContextVar[str | None]("conta_de_gastos", default=None)
logger = logging.getLogger(__name__)

_NANOS_POR_TOKEN_OPENAI = {"gpt-5.4": (2500, 250, 15000), "gpt-5.4-mini": (750, 75, 4500)}
_NANOS_POR_TOKEN_CLAUDE = {
    "claude-haiku-5-5": (100, 10, 125, 200, 500),
    "claude-sonnet-5-5": (2000, 100, 2500, 4000, 10000),
    "claude-opus-5-5": (4000, 200, 5000, 8000, 20000),
}
_NANOS_POR_TOKEN_DEEPSEEK = {"deepseek-flash": (300, 6, 1200), "deepseek-v4-pro": (1320, 44, 3960)}
_IMAGENS = {"gpt-image-2.6-flare", "gpt-image-2.6-sunburst"}


@contextmanager
def da_conta(conta: str | None):
    token = _conta.set(conta)
    try:
        yield
    finally:
        _conta.reset(token)


def conta_atual() -> str | None:
    return _conta.get()


def _tokens(dados, campo, padrao=None):
    valor = dados.get(campo, padrao)
    if type(valor) is not int or not 0 <= valor <= 10_000_000:
        raise ValueError
    return valor


def _custo(provedor, modelo, dados):
    if provedor == "venice":
        return None
    uso = dados["usage"]
    if modelo in _IMAGENS:
        entrada = uso["input_tokens_details"]
        return 5000 * _tokens(entrada, "text_tokens") + 8000 * _tokens(entrada, "image_tokens") + 30000 * _tokens(uso, "output_tokens")
    if provedor == "claude":
        entrada = _tokens(uso, "input_tokens")
        leitura = _tokens(uso, "cache_read_input_tokens", 0)
        escrita = _tokens(uso, "cache_creation_input_tokens", 0)
        escrita_longa = _tokens(uso.get("cache_creation") or {}, "ephemeral_1h_input_tokens", 0)
        tarifa = _NANOS_POR_TOKEN_CLAUDE[modelo]
        if modelo == "claude-haiku-5-5" and entrada + leitura + escrita > 100_000:
            tarifa = tuple(preco * 5 for preco in tarifa)
        tokens = (entrada, leitura, max(escrita - escrita_longa, 0), escrita_longa, _tokens(uso, "output_tokens"))
        return sum(quantidade * preco for quantidade, preco in zip(tokens, tarifa))
    saida = _tokens(uso, "completion_tokens")
    if provedor == "deepseek":
        tarifa = _NANOS_POR_TOKEN_DEEPSEEK[modelo]
        instante = datetime.fromtimestamp(dados["created"], UTC)
        if instante.weekday() >= 5 or instante.hour not in (1, 2, 3, 6, 7, 8, 9):
            tarifa = tuple(preco // 2 for preco in tarifa)
        tokens = (_tokens(uso, "prompt_cache_miss_tokens"), _tokens(uso, "prompt_cache_hit_tokens"), saida)
    else:
        tarifa = _NANOS_POR_TOKEN_OPENAI[modelo]
        entrada = _tokens(uso, "prompt_tokens")
        cache = _tokens(uso.get("prompt_tokens_details") or {}, "cached_tokens", 0)
        tokens = (max(entrada - cache, 0), cache, saida)
        if modelo == "gpt-5.4" and entrada > 272_000:
            tarifa = (tarifa[0] * 2, tarifa[1] * 2, tarifa[2] * 3 // 2)
    return sum(quantidade * preco for quantidade, preco in zip(tokens, tarifa))


def _preparar(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gastos_das_apis (
            conta TEXT NOT NULL,
            provedor TEXT NOT NULL,
            chamadas INTEGER NOT NULL,
            sem_valor INTEGER NOT NULL,
            nanos_usd INTEGER NOT NULL,
            PRIMARY KEY (conta, provedor)
        )
    """)


def registrar(provedor: str, modelo: str, dados: dict) -> None:
    conta = conta_atual()
    if conta is None:
        return
    try:
        custo = _custo(provedor, modelo, dados)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError, OSError):
        custo = None
    try:
        with database.get_db() as conn, conn:
            _preparar(conn)
            conn.execute("""
                INSERT INTO gastos_das_apis VALUES (?, ?, 1, ?, ?)
                ON CONFLICT(conta, provedor) DO UPDATE SET chamadas = chamadas + 1,
                sem_valor = sem_valor + excluded.sem_valor, nanos_usd = nanos_usd + excluded.nanos_usd
            """, (conta, provedor, int(custo is None), custo or 0))
    except Error:
        logger.warning("Não consegui registrar o gasto de API de %s.", provedor)


def resumo(conta: str):
    with database.get_db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='gastos_das_apis'").fetchone():
            return []
        return [dict(item) for item in conn.execute("""
            SELECT provedor, chamadas, sem_valor, nanos_usd / 1000000000.0 AS valor_usd
            FROM gastos_das_apis WHERE conta=? ORDER BY nanos_usd DESC, provedor
        """, (conta,))]
