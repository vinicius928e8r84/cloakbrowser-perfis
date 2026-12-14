import sqlite3

from starlette.requests import HTTPConnection

from . import acesso_perfis, database

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def disponivel(conexao: HTTPConnection) -> bool:
    from . import main

    return (
        database.RUNTIME.host_os == "macos"
        and main.AUTH_TOKEN is None
        and conexao.client is not None
        and conexao.client.host in _LOOPBACK
        and conexao.url.hostname in _LOOPBACK
    )


def exige_login() -> bool:
    with database.get_db() as conn:
        return conn.execute("SELECT 1 FROM conta_local_unificada LIMIT 1").fetchone() is not None


def vincular(conn: sqlite3.Connection, pessoa_id: str) -> None:
    local = acesso_perfis.ID_ABERTO
    conn.execute(
        "UPDATE profiles SET owner_person_id=? WHERE owner_person_id IS NULL OR owner_person_id=?",
        (pessoa_id, local),
    )
    conn.execute("UPDATE personal_profiles SET pessoa_id=? WHERE pessoa_id=?", (pessoa_id, local))
    conn.execute("UPDATE tasks SET criado_por=? WHERE criado_por=?", (pessoa_id, local))
    conn.execute("UPDATE task_events SET pessoa_id=? WHERE pessoa_id=?", (pessoa_id, local))
    conn.execute("UPDATE goal_snapshots SET pessoa_id=? WHERE pessoa_id=?", (pessoa_id, local))
    conn.execute("UPDATE convites_privilegiados SET criador=? WHERE criador=?", (pessoa_id, local))
    conn.execute("INSERT INTO conta_local_unificada (ativa) VALUES (1)")
