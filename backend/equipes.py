from __future__ import annotations

import datetime
import json
import sqlite3
import uuid

from .crm_erros import Conflito, Invalido, NaoEncontrado
from . import planos

PAPEIS_NA_EQUIPE = ("dono", "membro")
_TAMANHO_DO_NOME = 80


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _validar_nome(nome: str | None) -> str:
    valor = (nome or "").strip()
    if not valor or len(valor) > _TAMANHO_DO_NOME:
        raise Invalido(f"O nome da equipe precisa de 1 a {_TAMANHO_DO_NOME} caracteres.")
    return valor


def criar(conn: sqlite3.Connection, nome: str, descricao: str | None = None, *, primeira: str = "Principal") -> dict:
    nome_limpo = _validar_nome(nome)
    if conn.execute("SELECT 1 FROM teams WHERE nome = ?", (nome_limpo,)).fetchone():
        raise Conflito("Já existe uma equipe com esse nome.")
    equipe_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO teams (id, nome, descricao, criado_em) VALUES (?, ?, ?, ?)",
        (equipe_id, nome_limpo, (descricao or "").strip() or None, _agora()),
    )
    conn.execute("INSERT INTO team_layout(equipe_id,subdivisoes,tags) VALUES (?,?,'[]')",
                 (equipe_id, json.dumps([_validar_nome(primeira)])))
    conn.commit()
    return obter(conn, equipe_id)


def obter(conn: sqlite3.Connection, equipe_id: str) -> dict:
    linha = conn.execute("SELECT * FROM teams WHERE id = ?", (equipe_id,)).fetchone()
    if linha is None:
        raise NaoEncontrado("Equipe não encontrada.")
    equipe = dict(linha)
    equipe["membros"] = membros(conn, equipe_id)
    return equipe


def listar(conn: sqlite3.Connection) -> list[dict]:
    linhas = conn.execute("SELECT * FROM teams ORDER BY nome COLLATE NOCASE").fetchall()
    equipes = []
    for linha in linhas:
        equipe = dict(linha)
        equipe["membros"] = membros(conn, equipe["id"])
        equipes.append(equipe)
    return equipes


def atualizar(
    conn: sqlite3.Connection,
    equipe_id: str,
    nome: str | None = None,
    descricao: str | None = None,
) -> dict:
    atual = obter(conn, equipe_id)
    novo_nome = _validar_nome(nome) if nome is not None else atual["nome"]
    if novo_nome != atual["nome"] and conn.execute(
        "SELECT 1 FROM teams WHERE nome = ? AND id IS NOT ?", (novo_nome, equipe_id)
    ).fetchone():
        raise Conflito("Já existe uma equipe com esse nome.")
    nova_descricao = atual["descricao"] if descricao is None else ((descricao or "").strip() or None)
    conn.execute(
        "UPDATE teams SET nome = ?, descricao = ? WHERE id = ?",
        (novo_nome, nova_descricao, equipe_id),
    )
    conn.commit()
    return obter(conn, equipe_id)


def remover(conn: sqlite3.Connection, equipe_id: str) -> None:
    obter(conn, equipe_id)
    abertas = conn.execute(
        "SELECT COUNT(*) FROM tasks WHERE equipe_id = ? AND estado NOT IN ('feito', 'cancelada')",
        (equipe_id,),
    ).fetchone()[0]
    if abertas:
        raise Conflito("Essa equipe ainda tem tarefas abertas. Feche ou mova antes de apagar.")
    if conn.execute("SELECT 1 FROM profile_groups WHERE equipe_id=?", (equipe_id,)).fetchone():
        raise Conflito("Mova os perfis desta equipe antes de apagá-la.")
    conn.execute("DELETE FROM teams WHERE id = ?", (equipe_id,))
    conn.commit()


def membros(conn: sqlite3.Connection, equipe_id: str) -> list[dict]:
    linhas = conn.execute(
        """
        SELECT p.id, p.nome, p.email, p.papel AS papel_da_pessoa, p.ativo, m.papel
        FROM team_members m
        JOIN people p ON p.id = m.pessoa_id
        WHERE m.equipe_id = ?
        ORDER BY p.nome COLLATE NOCASE
        """,
        (equipe_id,),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def adicionar_membro(
    conn: sqlite3.Connection, equipe_id: str, pessoa_id: str, papel: str = "membro"
) -> dict:
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    obter(conn, equipe_id)
    if papel not in PAPEIS_NA_EQUIPE:
        raise Invalido("Papel na equipe inválido: use dono ou membro.")
    conta = conn.execute("SELECT papel FROM people WHERE id = ?", (pessoa_id,)).fetchone()
    if conta is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    planos.conferir_equipe(conn, equipe_id, pessoa_id, delegando_plus=papel == "dono" and conta[0] == "plus")
    conn.execute(
        """
        INSERT INTO team_members (equipe_id, pessoa_id, papel, criado_em) VALUES (?, ?, ?, ?)
        ON CONFLICT(equipe_id, pessoa_id) DO UPDATE SET papel = excluded.papel
        """,
        (equipe_id, pessoa_id, papel, _agora()),
    )
    conn.commit()
    return obter(conn, equipe_id)


def remover_membro(conn: sqlite3.Connection, equipe_id: str, pessoa_id: str) -> None:
    obter(conn, equipe_id)
    conn.execute(
        "DELETE FROM team_members WHERE equipe_id = ? AND pessoa_id = ?", (equipe_id, pessoa_id)
    )
    conn.commit()


def equipes_da_pessoa(conn: sqlite3.Connection, pessoa_id: str) -> list[dict]:
    linhas = conn.execute(
        """
        SELECT t.id, t.nome, m.papel
        FROM team_members m
        JOIN teams t ON t.id = m.equipe_id
        WHERE m.pessoa_id = ?
        ORDER BY t.nome COLLATE NOCASE
        """,
        (pessoa_id,),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def ids_das_equipes(conn: sqlite3.Connection, pessoa_id: str) -> set[str]:
    linhas = conn.execute("SELECT equipe_id FROM team_members WHERE pessoa_id = ? AND raiz=1", (pessoa_id,))
    return {linha[0] for linha in linhas}


def eh_membro(conn: sqlite3.Connection, pessoa_id: str, equipe_id: str | None) -> bool:
    if not equipe_id:
        return False
    return conn.execute(
        "SELECT 1 FROM team_members WHERE equipe_id = ? AND pessoa_id = ?", (equipe_id, pessoa_id)
    ).fetchone() is not None
