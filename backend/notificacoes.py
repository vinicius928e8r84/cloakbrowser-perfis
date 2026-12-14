from __future__ import annotations

import datetime
import sqlite3

from . import acesso_perfis
from .crm_erros import Invalido

_EPOCA = "1970-01-01T00:00:00+00:00"
_TIPOS_DIRETOS = ("atribuida", "mencao")


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _hoje() -> str:
    return datetime.date.today().isoformat()


def cursor(conn: sqlite3.Connection, pessoa_id: str) -> str:
    linha = conn.execute(
        "SELECT lida_ate FROM notification_cursors WHERE pessoa_id = ?", (pessoa_id,)
    ).fetchone()
    return linha["lida_ate"] if linha else _EPOCA


def _id_de(pessoa: dict) -> str | None:
    if pessoa.get("virtual") or pessoa.get("id") in acesso_perfis.VIRTUAIS:
        return None
    return pessoa.get("id")


def marcar_lidas(conn: sqlite3.Connection, pessoa: dict, ate: str | None = None) -> dict:
    pessoa_id = _id_de(pessoa)
    if pessoa_id is None:
        raise Invalido("O acesso local não tem caixa de avisos. Entre com uma conta.")
    instante = ate or _agora()
    try:
        datetime.datetime.fromisoformat(instante)
    except ValueError as erro:
        raise Invalido("Data inválida para marcar como lida.") from erro
    conn.execute(
        """
        INSERT INTO notification_cursors (pessoa_id, lida_ate) VALUES (?, ?)
        ON CONFLICT(pessoa_id) DO UPDATE SET lida_ate = excluded.lida_ate
        """,
        (pessoa_id, instante),
    )
    conn.commit()
    return {"lida_ate": instante}


def listar(
    conn: sqlite3.Connection, pessoa: dict, desde: str | None = None, limite: int = 50
) -> dict:
    pessoa_id = _id_de(pessoa)
    inicio = desde or (cursor(conn, pessoa_id) if pessoa_id else _EPOCA)
    limite = max(1, min(int(limite or 50), 200))
    ctx = acesso_perfis.contexto(conn, pessoa)
    itens: list[dict] = []

    if pessoa_id:
        diretos = conn.execute(
            f"""
            SELECT e.*, t.titulo AS tarefa_titulo, p.nome AS pessoa_nome
            FROM task_events e
            JOIN tasks t ON t.id = e.task_id
            LEFT JOIN people p ON p.id = e.pessoa_id
            WHERE e.alvo_id = ? AND e.criado_em > ? AND e.tipo IN ({', '.join('?' for _ in _TIPOS_DIRETOS)})
            ORDER BY e.criado_em DESC LIMIT ?
            """,
            (pessoa_id, inicio, *_TIPOS_DIRETOS, limite),
        ).fetchall()
        for linha in diretos:
            evento = dict(linha)
            if not acesso_perfis.tarefa_visivel(conn, pessoa, _da_tarefa(conn, evento["task_id"]), ctx):
                continue
            itens.append(_item(evento, evento["tipo"]))

    comentarios = conn.execute(
        """
        SELECT e.*, t.titulo AS tarefa_titulo, p.nome AS pessoa_nome
        FROM task_events e
        JOIN tasks t ON t.id = e.task_id
        LEFT JOIN people p ON p.id = e.pessoa_id
        WHERE e.tipo = 'comentario' AND e.alvo_id IS NULL AND e.criado_em > ?
        ORDER BY e.criado_em DESC LIMIT ?
        """,
        (inicio, limite),
    ).fetchall()
    for linha in comentarios:
        evento = dict(linha)
        if evento.get("pessoa_id") and evento["pessoa_id"] == pessoa_id:
            continue
        if not acesso_perfis.tarefa_visivel(conn, pessoa, _da_tarefa(conn, evento["task_id"]), ctx):
            continue
        itens.append(_item(evento, "comentario"))

    itens.extend(_atrasadas(conn, pessoa, ctx))
    itens.sort(key=lambda item: item["criado_em"], reverse=True)
    return {
        "itens": itens[:limite],
        "lida_ate": cursor(conn, pessoa_id) if pessoa_id else _EPOCA,
        "proximo": itens[0]["criado_em"] if itens else inicio,
    }


def _da_tarefa(conn: sqlite3.Connection, task_id: str) -> dict:
    linha = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(linha) if linha else {"id": task_id}


def _item(evento: dict, tipo: str) -> dict:
    return {
        "id": evento["id"],
        "tipo": tipo,
        "task_id": evento["task_id"],
        "titulo_da_tarefa": evento.get("tarefa_titulo") or "",
        "texto": evento.get("texto"),
        "pessoa": (
            {"id": evento.get("pessoa_id"), "nome": evento.get("pessoa_nome") or ""}
            if evento.get("pessoa_id")
            else None
        ),
        "criado_em": evento["criado_em"],
    }


def _atrasadas(conn: sqlite3.Connection, pessoa: dict, ctx: dict) -> list[dict]:
    pessoa_id = _id_de(pessoa)
    if pessoa_id is None:
        return []
    linhas = conn.execute(
        """
        SELECT * FROM tasks
        WHERE responsavel_id = ? AND prazo IS NOT NULL AND prazo < ?
              AND estado NOT IN ('feito', 'cancelada')
        ORDER BY prazo LIMIT 50
        """,
        (pessoa_id, _hoje()),
    ).fetchall()
    itens = []
    for linha in linhas:
        tarefa = dict(linha)
        if not acesso_perfis.tarefa_visivel(conn, pessoa, tarefa, ctx):
            continue
        itens.append(
            {
                "id": f"prazo:{tarefa['id']}",
                "tipo": "prazo",
                "task_id": tarefa["id"],
                "titulo_da_tarefa": tarefa["titulo"],
                "texto": f"Venceu em {tarefa['prazo']}.",
                "pessoa": None,
                "criado_em": f"{tarefa['prazo']}T00:00:00+00:00",
            }
        )
    return itens
