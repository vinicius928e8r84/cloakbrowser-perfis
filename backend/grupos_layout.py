import json
import sqlite3
import uuid

from .crm_erros import Invalido
from .grupos_schema import DestinoDePessoa, Grupos


def validar_nomes(nomes: list[str]) -> None:
    if len({n.casefold() for n in nomes}) != len(nomes):
        raise Invalido("Já existe um grupo ou subdivisão com esse nome.")
    for nome in nomes:
        if not nome or nome.strip() != nome or len(nome) > 80 or nome in {"__proto__", "constructor", "prototype"}:
            raise Invalido("Escolha um nome válido de até 80 caracteres.")


def gravar_layout(conn: sqlite3.Connection, dados: Grupos, agora: str, pessoa_id: str) -> dict[str, str]:
    ids = dict(conn.execute("SELECT nome, id FROM teams"))
    com_divisoes = {r[0] for r in conn.execute("SELECT equipe_id FROM team_layout WHERE json_array_length(subdivisoes) > 0")}
    validar_nomes(dados.groups)
    nomes = set(dados.groups)
    usados = set(ids) | dados.members.keys() | dados.subdivisions.keys() | dados.tags.keys() | (dados.tagsPastas or {}).keys()
    if not usados <= nomes or not set(dados.membership.values()) <= nomes:
        raise Invalido("Grupo ausente. Atualize a lista antes de tentar novamente.")
    for nome in dados.groups:
        divisoes = dados.subdivisions.get(nome, [])
        if nome not in ids and not divisoes:
            raise Invalido("Informe a primeira subdivisão do grupo.")
        if ids.get(nome) in com_divisoes and not divisoes:
            raise Invalido("O grupo precisa de pelo menos uma subdivisão.")
        validar_nomes(divisoes)
        tags = [t.model_dump() for t in dados.tags.get(nome, [])]
        if nome not in ids:
            ids[nome] = str(uuid.uuid4())
            conn.execute("INSERT INTO teams (id, nome, criado_em) VALUES (?, ?, ?)", (ids[nome], nome, agora))
        conn.execute("""
            INSERT INTO team_layout (equipe_id, subdivisoes, tags) VALUES (?, ?, ?)
            ON CONFLICT(equipe_id) DO UPDATE SET subdivisoes=excluded.subdivisoes, tags=excluded.tags
        """, (ids[nome], json.dumps(divisoes), json.dumps(tags)))
        conn.execute("""
            DELETE FROM team_member_subdivisions WHERE equipe_id=?
            AND subdivisao NOT IN (SELECT value FROM json_each(?))
        """, (ids[nome], json.dumps(divisoes)))
        conn.execute("""
            DELETE FROM folder_tags WHERE equipe_id=?
            AND subdivisao NOT IN (SELECT value FROM json_each(?))
        """, (ids[nome], json.dumps(divisoes)))
        if dados.tagsPastas is not None:
            pastas = dados.tagsPastas.get(nome, {})
            if pastas.keys() - set(divisoes):
                raise Invalido("A pasta das tags não existe mais. Atualize a lista.")
            conn.execute("DELETE FROM folder_tags WHERE equipe_id=?", (ids[nome],))
            conn.executemany("INSERT INTO folder_tags (equipe_id, subdivisao, tags) VALUES (?, ?, ?)", [
                (ids[nome], pasta, json.dumps([t.model_dump() for t in lista])) for pasta, lista in pastas.items() if lista
            ])
    if dados.tagsPerfis is not None:
        conn.execute("""
            INSERT INTO personal_tags (pessoa_id, tags) VALUES (?, ?)
            ON CONFLICT(pessoa_id) DO UPDATE SET tags=excluded.tags
        """, (pessoa_id, json.dumps([t.model_dump() for t in dados.tagsPerfis])))
    return ids


def gravar_vinculo(conn: sqlite3.Connection, equipe_id: str, destino: DestinoDePessoa, agora: str) -> None:
    ids = (equipe_id, destino.pessoa_id)
    conn.execute("""
        INSERT INTO team_members (equipe_id,pessoa_id,criado_em,raiz) VALUES (?,?,?,?)
        ON CONFLICT(equipe_id,pessoa_id) DO UPDATE SET raiz=MAX(raiz,excluded.raiz)
    """, (*ids, agora, int(destino.subgrupo is None)))
    if destino.gerenciar is not None:
        conn.execute("UPDATE team_members SET papel=? WHERE equipe_id=? AND pessoa_id=?",
                     ("dono" if destino.gerenciar else "membro", *ids))
    if destino.subgrupo is not None:
        conn.execute("""
            INSERT INTO team_member_subdivisions (equipe_id, pessoa_id, subdivisao, permissao_perfis)
            VALUES (?,?,?,?) ON CONFLICT(equipe_id,pessoa_id,subdivisao) DO UPDATE SET
            permissao_perfis=COALESCE(excluded.permissao_perfis, permissao_perfis)
        """, (*ids, destino.subgrupo, destino.permissao_perfis))
    elif destino.permissao_perfis is not None:
        conn.execute("UPDATE team_members SET permissao_perfis=? WHERE equipe_id=? AND pessoa_id=?",
                     (destino.permissao_perfis, *ids))
