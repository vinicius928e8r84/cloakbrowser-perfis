import hashlib
import json
import sqlite3

from . import pasta_pessoal


def ler_grupos(conn: sqlite3.Connection, pessoa_id: str) -> dict:
    nomes = []
    divisoes, tags, membros, grupos, destinos = {}, {}, {}, {}, {}
    for linha in conn.execute("""
        SELECT t.nome, l.subdivisoes, l.tags FROM teams t
        LEFT JOIN team_layout l ON t.id = l.equipe_id ORDER BY t.criado_em, t.id
    """):
        nome = linha["nome"]
        if nome not in nomes:
            nomes.append(nome)
        divisoes[nome] = json.loads(linha["subdivisoes"] or "[]")
        tags[nome] = json.loads(linha["tags"] or "[]")
    for pid, grupo, divisao in conn.execute("""
        SELECT g.profile_id, t.nome, g.subdivisao FROM profile_groups g JOIN teams t ON t.id = g.equipe_id
    """):
        grupos[pid] = grupo
        destinos[pid] = divisao
    tags_pastas = {}
    for grupo, pasta, lista in conn.execute("""
        SELECT t.nome, f.subdivisao, f.tags FROM folder_tags f JOIN teams t ON t.id=f.equipe_id
    """):
        tags_pastas.setdefault(grupo, {})[pasta] = json.loads(lista)
    tags_perfis = conn.execute("SELECT tags FROM personal_tags WHERE pessoa_id=?", (pessoa_id,)).fetchone()
    proprios = [r[0] for r in conn.execute("SELECT profile_id FROM personal_profiles WHERE pessoa_id=?", (pessoa_id,))]
    subgrupos = {}
    permissoes_das_pastas = {}
    for grupo, email, sub, permissao in conn.execute("""
        SELECT t.nome, p.email, s.subdivisao, s.permissao_perfis FROM team_member_subdivisions s
        JOIN teams t ON t.id=s.equipe_id JOIN people p ON p.id=s.pessoa_id ORDER BY s.subdivisao
    """):
        subgrupos.setdefault((grupo, email), []).append(sub)
        if permissao:
            permissoes_das_pastas.setdefault((grupo, email), {})[sub] = permissao
    for grupo, email, papel, data, raiz, permissao in conn.execute("""
        SELECT t.nome, p.email, m.papel, m.criado_em, m.raiz, m.permissao_perfis
          FROM team_members m JOIN teams t ON t.id=m.equipe_id JOIN people p ON p.id=m.pessoa_id
        UNION ALL
        SELECT t.nome, c.email, 'membro', m.criado_em, 1, NULL
          FROM team_contacts m JOIN teams t ON t.id=m.equipe_id JOIN group_contacts c ON c.id=m.contato_id
        ORDER BY 1, 2
    """):
        membro = {"email": email, "role": papel.capitalize(), "addedAt": data, "raiz": bool(raiz)}
        if (grupo, email) in subgrupos:
            membro["subgrupos"] = subgrupos[(grupo, email)]
        if permissao and raiz:
            membro["permissaoPerfis"] = permissao
        if (grupo, email) in permissoes_das_pastas:
            membro["permissoesDasPastas"] = permissoes_das_pastas[(grupo, email)]
        membros.setdefault(grupo, []).append(membro)
    usuarios = [dict(r) for r in conn.execute("SELECT id, nome AS name, email FROM group_contacts ORDER BY id")]
    compartilhados = [r[0] for r in conn.execute("""SELECT pp.profile_id FROM personal_profiles pp
        JOIN profile_access a ON a.profile_id=pp.profile_id WHERE pp.pessoa_id<>? AND a.pessoa_id=?""", (pessoa_id, pessoa_id))]
    dados = {
        "ownedPersonalProfiles": proprios, "sharedPersonalProfiles": sorted(set(compartilhados) | pasta_pessoal.recebidos(conn, pessoa_id)),
        "groups": nomes, "membership": grupos, "subdivisionMembership": destinos, "subdivisions": divisoes,
        "tags": tags, "tagsPastas": tags_pastas, "tagsPerfis": json.loads(tags_perfis[0]) if tags_perfis else [],
        "members": membros, "users": usuarios,
    }
    versao = hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()
    return {"versao": versao, "dados": dados}
