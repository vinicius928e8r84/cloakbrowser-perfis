import json
import uuid

from .crm_erros import Invalido


def obter_destino(conn, grupo, subdivisao):
    linha = conn.execute("""
        SELECT t.id FROM teams t LEFT JOIN team_layout l ON l.equipe_id=t.id
        WHERE t.nome=? AND (? IS NULL OR ? IN (SELECT value FROM json_each(l.subdivisoes)))
    """, (grupo, subdivisao, subdivisao)).fetchone()
    if not linha:
        raise Invalido("Selecione uma subdivisão existente.")
    return linha[0], subdivisao


def pasta_local(conn, grupo, agora, *, migrando=False):
    conn.execute("INSERT OR IGNORE INTO teams (id,nome,criado_em) VALUES (?,?,?)",
                 (str(uuid.uuid4()), grupo, agora))
    equipe, raw = conn.execute("""
        SELECT t.id, l.subdivisoes FROM teams t LEFT JOIN team_layout l ON l.equipe_id=t.id WHERE t.nome=?
    """, (grupo,)).fetchone()
    subs = json.loads(raw or "[]")
    base = "Perfis existentes" if migrando else "Principal"
    nome = base
    if migrando:
        usados = {s.casefold() for s in subs}
        i = 2
        while nome.casefold() in usados:
            nome = f"{base} {i}"
            i += 1
    if nome not in subs:
        conn.execute("""
            INSERT INTO team_layout (equipe_id, subdivisoes, tags) VALUES (?, ?, '[]')
            ON CONFLICT(equipe_id) DO UPDATE SET subdivisoes=excluded.subdivisoes
        """, (equipe, json.dumps([*subs, nome])))
    return equipe, nome


def migrar(conn, agora):
    linhas = conn.execute("""
        SELECT p.id, COALESCE(t.nome, 'Geral') FROM profiles p
        LEFT JOIN profile_groups g ON p.id=g.profile_id LEFT JOIN teams t ON t.id=g.equipe_id
        WHERE g.subdivisao IS NULL AND NOT EXISTS (SELECT 1 FROM personal_profiles pp WHERE pp.profile_id=p.id)
    """).fetchall()
    destinos = {}
    for pid, grupo in linhas:
        if grupo not in destinos:
            destinos[grupo] = pasta_local(conn, grupo, agora, migrando=True)
        conn.execute("""
            INSERT INTO profile_groups (profile_id, equipe_id, subdivisao) VALUES (?, ?, ?)
            ON CONFLICT(profile_id) DO UPDATE SET subdivisao=excluded.subdivisao
        """, (pid, *destinos[grupo]))
