from __future__ import annotations

import datetime
import hashlib
import secrets
import sqlite3
import uuid

DIAS_DE_VALIDADE = 30
_RENOVAR_CADA = datetime.timedelta(minutes=5)
_FOLGA = datetime.timedelta(days=1)
_MARCA_TEMPORARIA = "."
_CHAVE_DA_EXECUCAO = secrets.token_bytes(32)


def agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _hash_do_token(token: str) -> str:
    dados = token.encode("utf-8")
    if token.startswith(_MARCA_TEMPORARIA):
        dados = _CHAVE_DA_EXECUCAO + dados
    return hashlib.sha256(dados).hexdigest()


def _instante(valor: str | None) -> datetime.datetime | None:
    if not valor:
        return None
    try:
        lido = datetime.datetime.fromisoformat(valor)
    except ValueError:
        return None
    if lido.tzinfo is None:
        return lido.replace(tzinfo=datetime.timezone.utc)
    return lido


def criar(
    conn: sqlite3.Connection, pessoa_id: str, aparelho: str | None = None, *, so_nesta_execucao: bool = False
) -> str:
    token = secrets.token_urlsafe(32)
    if so_nesta_execucao:
        token = _MARCA_TEMPORARIA + token
    instante = agora()
    conn.execute(
        """
        INSERT INTO sessions
            (id, pessoa_id, token_hash, criado_em, expira_em, ultimo_uso_em, revogada_em, aparelho)
        VALUES (?, ?, ?, ?, ?, ?, NULL, ?)
        """,
        (
            str(uuid.uuid4()),
            pessoa_id,
            _hash_do_token(token),
            instante.isoformat(),
            (instante + datetime.timedelta(days=DIAS_DE_VALIDADE)).isoformat(),
            instante.isoformat(),
            (aparelho or "")[:200] or None,
        ),
    )
    conn.commit()
    return token


def procurar(conn: sqlite3.Connection, token: str | None) -> dict | None:
    if not token:
        return None
    linha = conn.execute(
        """
        SELECT s.id AS sessao_id, s.criado_em AS sessao_criada_em, s.expira_em,
               s.aparelho, p.*
        FROM sessions s
        JOIN people p ON p.id = s.pessoa_id
        WHERE s.token_hash = ? AND s.revogada_em IS NULL
        """,
        (_hash_do_token(token),),
    ).fetchone()
    if linha is None:
        return None
    pessoa = dict(linha)
    pessoa.pop("senha_hash", None)
    if not pessoa.get("ativo"):
        return None
    expira = _instante(pessoa.get("expira_em"))
    if expira is None or expira <= agora():
        return None
    _renovar(conn, pessoa)
    return pessoa


def _renovar(conn: sqlite3.Connection, pessoa: dict) -> None:
    instante = agora()
    ultimo = _instante(pessoa.get("ultimo_uso_em")) or _instante(pessoa.get("sessao_criada_em"))
    expira = _instante(pessoa.get("expira_em"))
    if ultimo is None or expira is None:
        return
    if instante - ultimo < _RENOVAR_CADA and expira - instante > _FOLGA:
        return
    conn.execute(
        "UPDATE sessions SET ultimo_uso_em = ?, expira_em = ? WHERE id = ?",
        (
            instante.isoformat(),
            (instante + datetime.timedelta(days=DIAS_DE_VALIDADE)).isoformat(),
            pessoa["sessao_id"],
        ),
    )
    conn.commit()


def revogar(conn: sqlite3.Connection, sessao_id: str) -> None:
    conn.execute(
        "UPDATE sessions SET revogada_em = ? WHERE id = ? AND revogada_em IS NULL",
        (agora().isoformat(), sessao_id),
    )
    conn.commit()


def revogar_da_pessoa(conn: sqlite3.Connection, pessoa_id: str) -> None:
    conn.execute(
        "UPDATE sessions SET revogada_em = ? WHERE pessoa_id = ? AND revogada_em IS NULL",
        (agora().isoformat(), pessoa_id),
    )
    conn.commit()


def revogar_outras(conn: sqlite3.Connection, pessoa_id: str, manter: str | None) -> None:
    conn.execute(
        """
        UPDATE sessions SET revogada_em = ?
        WHERE pessoa_id = ? AND revogada_em IS NULL AND id IS NOT ?
        """,
        (agora().isoformat(), pessoa_id, manter),
    )
    conn.commit()


def listar(conn: sqlite3.Connection, pessoa_id: str) -> list[dict]:
    linhas = conn.execute(
        """
        SELECT id, criado_em, expira_em, ultimo_uso_em, aparelho
        FROM sessions
        WHERE pessoa_id = ? AND revogada_em IS NULL
        ORDER BY ultimo_uso_em DESC
        """,
        (pessoa_id,),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def limpar_vencidas(conn: sqlite3.Connection) -> None:
    conn.execute(
        "DELETE FROM sessions WHERE expira_em <= ? OR revogada_em IS NOT NULL",
        ((agora() - datetime.timedelta(days=1)).isoformat(),),
    )
    conn.commit()
