from __future__ import annotations

import datetime
import json
import sqlite3
import uuid

from . import equipes, pasta_pessoal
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
    return papel_de(pessoa) in ("fundador", "admin")


def eh_virtual(pessoa: dict) -> bool:
    return pessoa.get("id") in VIRTUAIS


def pode_escrever(pessoa: dict) -> bool:
    return papel_de(pessoa) in ("fundador", "admin", "plus", "essencial", "operador")


def grupos_gerenciados(conn, pessoa):
    if papel_de(pessoa) != "plus":
        return {}
    return dict(conn.execute("""
        SELECT t.id, t.nome FROM team_members m JOIN teams t ON t.id=m.equipe_id
        WHERE m.pessoa_id=? AND m.raiz=1 AND m.papel='dono'
    """, (pessoa["id"],)))


def gerencia_grupo(conn, pessoa, grupo):
    return grupo in grupos_gerenciados(conn, pessoa).values()


def grupos_para_convite(conn, pessoa):
    if pessoa.get("virtual"):
        return {}
    papel = papel_de(pessoa)
    if papel == "plus":
        return grupos_gerenciados(conn, pessoa)
    if papel == "fundador":
        return dict(conn.execute("SELECT id, nome FROM teams"))
    if papel == "admin":
        return dict(conn.execute("""
            SELECT t.id, t.nome FROM team_members m JOIN teams t ON t.id=m.equipe_id
            WHERE m.pessoa_id=? AND m.raiz=1 AND m.papel='dono'
        """, (pessoa["id"],)))
    return {}


def exigir_admin_de_contas(pessoa):
    if papel_de(pessoa) != "fundador" or pessoa.get("virtual"):
        raise Proibido("Só Admin pode convidar ou cadastrar usuários.")


def pode_editar_perfil(conn, pessoa, profile_id):
    titular = pasta_pessoal.dono(conn, profile_id)
    if e_admin(pessoa):
        return not titular or pode_ver_perfil(conn, pessoa, profile_id, "usar")
    if titular:
        return papel_de(pessoa) == "essencial" and titular == pessoa["id"]
    permissao = permissoes_dos_vinculos(conn, pessoa, profile_id).get(profile_id)
    if permissao:
        return permissao == "gerenciar"
    if papel_de(pessoa) != "plus":
        return False
    destino = conn.execute("SELECT equipe_id FROM profile_groups WHERE profile_id=?", (profile_id,)).fetchone()
    return bool(destino and destino[0] in grupos_gerenciados(conn, pessoa))


def exigir_escrita(pessoa: dict) -> None:
    if not pode_escrever(pessoa):
        raise Proibido("Seu acesso é só de leitura.")


def exigir_admin(pessoa: dict) -> None:
    if not e_admin(pessoa):
        raise Proibido("Só um administrador pode fazer isso.")


def pastas_da_pessoa(conn, pessoa_id):
    pastas = {}
    for nome, raiz, sub in conn.execute("""
        SELECT t.nome, m.raiz, s.subdivisao FROM team_members m JOIN teams t ON t.id=m.equipe_id
        LEFT JOIN team_member_subdivisions s ON s.equipe_id=m.equipe_id AND s.pessoa_id=m.pessoa_id
        WHERE m.pessoa_id=?
    """, (pessoa_id,)):
        destinos = pastas.setdefault(nome, set())
        if raiz:
            destinos.add(None)
        if sub is not None:
            destinos.add(sub)
    return pastas


def permite_pasta(pastas, grupo, sub):
    destinos = pastas.get(grupo, ())
    return None in destinos or sub in destinos


_PERFIS_DA_PASTA = """
    SELECT p.id FROM profiles p LEFT JOIN profile_groups g ON g.profile_id=p.id
    JOIN teams t ON (t.id=g.equipe_id OR (g.equipe_id IS NULL AND t.nome='Geral'))
    JOIN team_members m ON m.equipe_id=t.id AND m.pessoa_id=?
    WHERE NOT EXISTS (SELECT 1 FROM personal_profiles pp WHERE pp.profile_id=p.id) AND (m.raiz=1 OR EXISTS (SELECT 1 FROM team_member_subdivisions s
          WHERE s.pessoa_id=m.pessoa_id AND s.equipe_id=t.id AND s.subdivisao=g.subdivisao))
"""


def permissoes_dos_vinculos(conn, pessoa, profile_id=None):
    linhas = conn.execute("""
        SELECT p.id, COALESCE(s.permissao_perfis, CASE WHEN m.raiz=1 THEN m.permissao_perfis END)
        FROM profiles p LEFT JOIN profile_groups g ON g.profile_id=p.id
        JOIN teams t ON (t.id=g.equipe_id OR (g.equipe_id IS NULL AND t.nome='Geral'))
        JOIN team_members m ON m.equipe_id=t.id AND m.pessoa_id=?
        LEFT JOIN team_member_subdivisions s
            ON s.equipe_id=m.equipe_id AND s.pessoa_id=m.pessoa_id AND s.subdivisao=g.subdivisao
        WHERE NOT EXISTS (SELECT 1 FROM personal_profiles pp WHERE pp.profile_id=p.id)
          AND (? IS NULL OR p.id=?)
    """, (pessoa["id"], profile_id, profile_id))
    return {pid: nivel if pode_escrever(pessoa) else "ver" for pid, nivel in linhas if nivel}


def contexto(conn: sqlite3.Connection, pessoa: dict) -> dict:
    if e_admin(pessoa) or eh_virtual(pessoa):
        return {"admin": True, "visiveis": None, "equipes": set()}
    linhas = conn.execute(
        "SELECT profile_id FROM profile_access WHERE pessoa_id = ?", (pessoa["id"],)
    ).fetchall()
    visiveis = {linha[0] for linha in linhas} | pasta_pessoal.recebidos(conn, pessoa["id"])
    visiveis.update(r[0] for r in conn.execute("SELECT profile_id FROM personal_profiles WHERE pessoa_id=?", (pessoa["id"],)))
    donos = conn.execute(
        "SELECT id FROM profiles WHERE owner_person_id = ? AND id NOT IN (SELECT profile_id FROM personal_profiles)", (pessoa["id"],)
    ).fetchall()
    visiveis.update(linha[0] for linha in donos)
    visiveis.update(r[0] for r in conn.execute(_PERFIS_DA_PASTA, (pessoa["id"],)))
    return {"pastas": pastas_da_pessoa(conn, pessoa["id"]), "admin": False, "visiveis": visiveis, "equipes": equipes.ids_das_equipes(conn, pessoa["id"])}


def nivel_no_perfil(conn: sqlite3.Connection, pessoa: dict, profile_id: str) -> int | None:
    dono = conn.execute(
        "SELECT owner_person_id FROM profiles WHERE id = ?", (profile_id,)
    ).fetchone()
    if dono is None:
        return None
    titular = pasta_pessoal.dono(conn, profile_id)
    if titular:
        if titular == pessoa["id"]:
            return NIVEIS["administrar"]
        direto = conn.execute("SELECT nivel FROM profile_access WHERE profile_id=? AND pessoa_id=?",
                              (profile_id, pessoa["id"])).fetchone()
        niveis = [NIVEIS[r[1]] for r in conn.execute(pasta_pessoal.ACESSOS_DE_GRUPO + " AND a.profile_id=?", (pessoa["id"], profile_id))]
        if direto:
            niveis.append(NIVEIS[direto[0]])
        return max(niveis, default=None)
    if e_admin(pessoa) or eh_virtual(pessoa):
        return NIVEIS["administrar"]
    if dono["owner_person_id"] == pessoa["id"]:
        return NIVEIS["administrar"]
    linha = conn.execute(
        "SELECT nivel FROM profile_access WHERE profile_id = ? AND pessoa_id = ?",
        (profile_id, pessoa["id"]),
    ).fetchone()
    direto = NIVEIS[linha["nivel"]] if linha else 0
    pasta = conn.execute(_PERFIS_DA_PASTA + " AND p.id=?", (pessoa["id"], profile_id)).fetchone()
    permissao = permissoes_dos_vinculos(conn, pessoa, profile_id).get(profile_id)
    herdado = NIVEIS["ver" if permissao == "ver" or not pode_escrever(pessoa) else "usar"] if pasta else 0
    return max(direto, herdado) or None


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


def participa_da_tarefa(pessoa: dict, tarefa: dict) -> bool:
    return bool(pessoa.get("id")) and pessoa["id"] in (tarefa.get("criado_por"), tarefa.get("responsavel_id"))


def tarefa_visivel(conn: sqlite3.Connection, pessoa: dict, tarefa: dict, ctx: dict | None = None) -> bool:
    if participa_da_tarefa(pessoa, tarefa):
        return True
    if gerencia_tarefa(conn, pessoa, tarefa):
        return True
    if not tarefa.get("mostrar_equipe") or pessoa.get("virtual") or not pessoa.get("ativo", True):
        return False
    if tarefa.get("equipe_id"):
        return equipes.eh_membro(conn, pessoa["id"], tarefa["equipe_id"])
    destino = conn.execute("SELECT ref_id FROM task_links WHERE task_id=? AND kind='grupo'", (tarefa["id"],)).fetchone()
    if destino:
        pastas = (ctx or {}).get("pastas")
        if pastas is None:
            pastas = pastas_da_pessoa(conn, pessoa["id"])
        return permite_pasta(pastas, *json.loads(destino[0]))
    return conn.execute("SELECT 1 FROM team_members LIMIT 1").fetchone() is None


def gerencia_tarefa(conn, pessoa, tarefa):
    grupos = grupos_gerenciados(conn, pessoa)
    if not grupos:
        return False
    destino = conn.execute("SELECT ref_id FROM task_links WHERE task_id=? AND kind='grupo'", (tarefa["id"],)).fetchone()
    if destino:
        grupo, _ = json.loads(destino[0])
        return grupo in grupos.values()
    return tarefa.get("equipe_id") in grupos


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
    if pasta_pessoal.dono(conn, profile_id):
        if not pessoa_id:
            raise Invalido("A pasta pessoal precisa de um titular.")
        conn.execute("UPDATE personal_profiles SET pessoa_id=? WHERE profile_id=?", (pessoa_id, profile_id))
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
