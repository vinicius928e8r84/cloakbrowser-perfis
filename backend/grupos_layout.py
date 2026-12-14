import json
import sqlite3
import uuid

from .crm_erros import Invalido
from .grupos_schema import Grupos


def validar_nomes(nomes: list[str]) -> None:
    if len({n.casefold() for n in nomes}) != len(nomes):
        raise Invalido("Já existe um grupo ou subdivisão com esse nome.")
    for nome in nomes:
        if not nome or nome.strip() != nome or len(nome) > 80 or nome in {"__proto__", "constructor", "prototype"}:
            raise Invalido("Escolha um nome válido de até 80 caracteres.")


def gravar_layout(conn: sqlite3.Connection, dados: Grupos, agora: str) -> dict[str, str]:
    ids = dict(conn.execute("SELECT nome, id FROM teams"))
    validar_nomes(dados.groups)
    nomes = set(dados.groups)
    usados = set(ids) | dados.members.keys() | dados.subdivisions.keys() | dados.tags.keys()
    if not usados <= nomes or not set(dados.membership.values()) <= nomes:
        raise Invalido("Grupo ausente. Atualize a lista antes de tentar novamente.")
    for nome in dados.groups:
        divisoes = dados.subdivisions.get(nome, [])
        if nome not in ids and not divisoes:
            raise Invalido("Informe a primeira subdivisão do grupo.")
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
    return ids
