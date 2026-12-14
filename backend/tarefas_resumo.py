import sqlite3

from . import acesso_perfis


def pode_gerenciar(conn, pessoa, tarefa):
    return (acesso_perfis.e_admin(pessoa) and acesso_perfis.participa_da_tarefa(pessoa, tarefa)
            or acesso_perfis.gerencia_tarefa(conn, pessoa, tarefa))


def pode_editar(conn, pessoa, tarefa):
    return pode_gerenciar(conn, pessoa, tarefa) or (
        acesso_perfis.pode_escrever(pessoa) and pessoa["id"] == tarefa["responsavel_id"]
    )


def _com_links(conn: sqlite3.Connection, tarefas: list[dict]) -> list[dict]:
    if not tarefas:
        return tarefas
    ids = [tarefa["id"] for tarefa in tarefas]
    marcadores = ", ".join("?" for _ in ids)
    linhas = conn.execute(
        f"SELECT * FROM task_links WHERE task_id IN ({marcadores})", ids
    ).fetchall()
    por_tarefa: dict[str, list[dict]] = {}
    for linha in linhas:
        por_tarefa.setdefault(linha["task_id"], []).append(dict(linha))
    for tarefa in tarefas:
        tarefa["links"] = por_tarefa.get(tarefa["id"], [])
    return tarefas


def _com_contagem_de_comentarios(conn: sqlite3.Connection, tarefas: list[dict]) -> list[dict]:
    if not tarefas:
        return tarefas
    ids = [tarefa["id"] for tarefa in tarefas]
    marcadores = ", ".join("?" for _ in ids)
    linhas = conn.execute(
        f"""
        SELECT task_id, COUNT(*) AS total FROM task_events
        WHERE task_id IN ({marcadores}) AND tipo = 'comentario'
        GROUP BY task_id
        """,
        ids,
    ).fetchall()
    contagem = {linha["task_id"]: int(linha["total"]) for linha in linhas}
    for tarefa in tarefas:
        tarefa["comentarios"] = contagem.get(tarefa["id"], 0)
    return tarefas


def resumo(conn: sqlite3.Connection, pessoa: dict, tarefas: list[dict]) -> list[dict]:
    tarefas = _com_links(conn, tarefas)
    tarefas = _com_contagem_de_comentarios(conn, tarefas)
    itens = []
    for tarefa in tarefas:
        itens.append(
            {
                "id": tarefa["id"],
                "mostrar_equipe": bool(tarefa["mostrar_equipe"]),
                "pode_editar": pode_editar(conn, pessoa, tarefa),
                "pode_gerenciar": pode_gerenciar(conn, pessoa, tarefa),
                "titulo": tarefa["titulo"],
                "estado": tarefa["estado"],
                "prioridade": tarefa["prioridade"],
                "responsavel": (
                    {"id": tarefa["responsavel_id"], "nome": tarefa["responsavel_nome"]}
                    if tarefa.get("responsavel_id")
                    else None
                ),
                "equipe": (
                    {"id": tarefa["equipe_id"], "nome": tarefa["equipe_nome"]}
                    if tarefa.get("equipe_id")
                    else None
                ),
                "prazo": tarefa["prazo"],
                "concluido_em": tarefa["concluido_em"],
                "sort_order": tarefa["sort_order"],
                "links": tarefa["links"],
                "comentarios": tarefa["comentarios"],
                "atualizado_em": tarefa["atualizado_em"],
            }
        )
    return itens


def links_da(conn: sqlite3.Connection, tarefa_id: str) -> list[dict]:
    linhas = conn.execute("SELECT * FROM task_links WHERE task_id = ?", (tarefa_id,)).fetchall()
    return [dict(linha) for linha in linhas]
