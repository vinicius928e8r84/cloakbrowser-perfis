from __future__ import annotations

import datetime
import sqlite3
import uuid

from . import equipes
from .crm_erros import Invalido, NaoEncontrado, Proibido

NIVEIS = {"ver": 1, "usar": 2, "administrar": 3}
ID_ABERTO = "aberto"
ID_DA_MAQUINA = "maquina"
VIRTUAIS = frozenset({ID_ABERTO, ID_DA_MAQUINA})


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def papel_de(pessoa: dict) -> str:
    return pessoa.get("papel") or "operador"


def e_admin(pessoa: dict) -> bool:
    return papel_de(pessoa) == "admin"


def eh_virtual(pessoa: dict) -> bool:
    return pessoa.get("id") in VIRTUAIS


def pode_escrever(pessoa: dict) -> bool:
    return papel_de(pessoa) in ("admin", "operador")


def exigir_escrita(pessoa: dict) -> None:
    if not pode_escrever(pessoa):
        raise Proibido("Seu acesso é só de leitura.")


def exigir_admin(pessoa: dict) -> None:
    if not e_admin(pessoa):
        raise Proibido("Só um administrador pode fazer isso.")


def contexto(conn: sqlite3.Connection, pessoa: dict) -> dict:
    if e_admin(pessoa) or eh_virtual(pessoa):
        return {"admin": True, "visiveis": None, "equipes": set()}
    linhas = conn.execute(
        "SELECT profile_id FROM profile_access WHERE pessoa_id = ?", (pessoa["id"],)
    ).fetchall()
    visiveis = {linha[0] for linha in linhas}
    donos = conn.execute(
        "SELECT id FROM profiles WHERE owner_person_id = ?", (pessoa["id"],)
    ).fetchall()
    visiveis.update(linha[0] for linha in donos)
    return {"admin": False, "visiveis": visiveis, "equipes": equipes.ids_das_equipes(conn, pessoa["id"])}


def nivel_no_perfil(conn: sqlite3.Connection, pessoa: dict, profile_id: str) -> int | None:
    dono = conn.execute(
        "SELECT owner_person_id FROM profiles WHERE id = ?", (profile_id,)
    ).fetchone()
    if dono is None:
        return None
    if e_admin(pessoa) or eh_virtual(pessoa):
        return NIVEIS["administrar"]
    if dono["owner_person_id"] == pessoa["id"]:
        return NIVEIS["administrar"]
    linha = conn.execute(
        "SELECT nivel FROM profile_access WHERE profile_id = ? AND pessoa_id = ?",
        (profile_id, pessoa["id"]),
    ).fetchone()
    if linha is None:
        return None
    return NIVEIS.get(linha["nivel"])


def pode_ver_perfil(
    conn: sqlite3.Connection, pessoa: dict, profile_id: str, nivel_minimo: str = "ver"
) -> bool:
    nivel = nivel_no_perfil(conn, pessoa, profile_id)
    return nivel is not None and nivel >= NIVEIS[nivel_minimo]


def exigir_perfil(
    conn: sqlite3.Connection, pessoa: dict, profile_id: str, nivel_minimo: str = "ver"
) -> None:
    if not pode_ver_perfil(conn, pessoa, profile_id, nivel_minimo):
        raise Proibido("Você não tem acesso a esse perfil.")


def exigir_nivel(
    conn: sqlite3.Connection, pessoa: dict, profile_id: str, nivel_minimo: str
) -> None:
    exigir_escrita(pessoa)
    exigir_perfil(conn, pessoa, profile_id, nivel_minimo)


def tarefa_visivel(conn: sqlite3.Connection, pessoa: dict, tarefa: dict, ctx: dict | None = None) -> bool:
    contexto_pronto = ctx or contexto(conn, pessoa)
    if contexto_pronto["admin"]:
        return True
    if tarefa.get("responsavel_id") == pessoa["id"] or tarefa.get("criado_por") == pessoa["id"]:
        return True
    if tarefa.get("equipe_id") and tarefa["equipe_id"] in contexto_pronto["equipes"]:
        return True
    alvos = conn.execute(
        "SELECT ref_id FROM task_links WHERE task_id = ? AND kind = 'perfil'", (tarefa["id"],)
    ).fetchall()
    return any(alvo[0] in contexto_pronto["visiveis"] for alvo in alvos)


def tarefa_visivel_por_id(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str) -> bool:
    linha = conn.execute("SELECT * FROM tasks WHERE id = ?", (tarefa_id,)).fetchone()
    if linha is None:
        return False
    return tarefa_visivel(conn, pessoa, dict(linha))


def definir_dono(conn: sqlite3.Connection, profile_id: str, pessoa_id: str | None) -> None:
    if conn.execute("SELECT 1 FROM profiles WHERE id = ?", (profile_id,)).fetchone() is None:
        raise NaoEncontrado("Perfil não encontrado.")
    if pessoa_id and conn.execute("SELECT 1 FROM people WHERE id = ?", (pessoa_id,)).fetchone() is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    conn.execute("UPDATE profiles SET owner_person_id = ? WHERE id = ?", (pessoa_id, profile_id))
    conn.commit()


def listar_acesso(conn: sqlite3.Connection, profile_id: str) -> list[dict]:
    linhas = conn.execute(
        """
        SELECT a.pessoa_id, a.nivel, a.criado_em, p.nome, p.email
        FROM profile_access a
        JOIN people p ON p.id = a.pessoa_id
        WHERE a.profile_id = ?
        ORDER BY p.nome COLLATE NOCASE
        """,
        (profile_id,),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def liberar(
    conn: sqlite3.Connection, profile_id: str, pessoa_id: str, nivel: str = "ver"
) -> None:
    if nivel not in NIVEIS:
        raise Invalido("Nível inválido: use ver, usar ou administrar.")
    if conn.execute("SELECT 1 FROM profiles WHERE id = ?", (profile_id,)).fetchone() is None:
        raise NaoEncontrado("Perfil não encontrado.")
    if conn.execute("SELECT 1 FROM people WHERE id = ?", (pessoa_id,)).fetchone() is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    conn.execute(
        """
        INSERT INTO profile_access (profile_id, pessoa_id, nivel, criado_em) VALUES (?, ?, ?, ?)
        ON CONFLICT(profile_id, pessoa_id) DO UPDATE SET nivel = excluded.nivel
        """,
        (profile_id, pessoa_id, nivel, _agora()),
    )
    conn.commit()


def remover_acesso(conn: sqlite3.Connection, profile_id: str, pessoa_id: str) -> None:
    conn.execute(
        "DELETE FROM profile_access WHERE profile_id = ? AND pessoa_id = ?",
        (profile_id, pessoa_id),
    )
    conn.commit()


def pode_administrar_perfil(conn: sqlite3.Connection, pessoa: dict, profile_id: str) -> bool:
    nivel = nivel_no_perfil(conn, pessoa, profile_id)
    return nivel is not None and nivel >= NIVEIS["administrar"]


def novo_link_de_equipe(conn: sqlite3.Connection, tarefa_id: str, equipe_id: str) -> str:
    link_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO task_links (id, task_id, kind, ref_id, rotulo, criado_em) VALUES (?, ?, 'equipe', ?, ?, ?)",
        (link_id, tarefa_id, equipe_id, None, _agora()),
    )
    return link_id
