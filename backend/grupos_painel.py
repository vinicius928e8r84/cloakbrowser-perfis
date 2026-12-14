from __future__ import annotations

import datetime
import hashlib
import json
import sqlite3
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from .grupos_schema import Grupos, Alteracao

from .crm_gestao_routes import proteger_conta
from . import acesso_perfis, crm_erros, crm_identidade, database, pessoas, pasta_pessoal, planos

router = APIRouter(prefix="/api/grupos")
GERAL = "Geral"
Pessoa = Annotated[dict, Depends(crm_identidade.pessoa_atual)]


def _ler(conn: sqlite3.Connection, pessoa_id: str) -> dict:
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
    proprios = [r[0] for r in conn.execute("SELECT profile_id FROM personal_profiles WHERE pessoa_id=?", (pessoa_id,))]
    subgrupos = {}
    for grupo, email, sub in conn.execute("""
        SELECT t.nome, p.email, s.subdivisao FROM team_member_subdivisions s
        JOIN teams t ON t.id=s.equipe_id JOIN people p ON p.id=s.pessoa_id ORDER BY s.subdivisao
    """):
        subgrupos.setdefault((grupo, email), []).append(sub)
    for grupo, email, papel, data, raiz in conn.execute("""
        SELECT t.nome, p.email, m.papel, m.criado_em, m.raiz
          FROM team_members m JOIN teams t ON t.id=m.equipe_id JOIN people p ON p.id=m.pessoa_id
        UNION ALL
        SELECT t.nome, c.email, 'membro', m.criado_em, 1
          FROM team_contacts m JOIN teams t ON t.id=m.equipe_id JOIN group_contacts c ON c.id=m.contato_id
        ORDER BY 1, 2
    """):
        membro = {"email": email, "role": papel.capitalize(), "addedAt": data, "raiz": bool(raiz)}
        if (grupo, email) in subgrupos:
            membro["subgrupos"] = subgrupos[(grupo, email)]
        membros.setdefault(grupo, []).append(membro)
    usuarios = [dict(r) for r in conn.execute("SELECT id, nome AS name, email FROM group_contacts ORDER BY id")]
    compartilhados = [r[0] for r in conn.execute("""SELECT pp.profile_id FROM personal_profiles pp
        JOIN profile_access a ON a.profile_id=pp.profile_id WHERE pp.pessoa_id<>? AND a.pessoa_id=?""", (pessoa_id, pessoa_id))]
    dados = {
        "ownedPersonalProfiles": proprios, "sharedPersonalProfiles": sorted(set(compartilhados) | pasta_pessoal.recebidos(conn, pessoa_id)),
        "groups": nomes, "membership": grupos, "subdivisionMembership": destinos, "subdivisions": divisoes,
        "tags": tags, "members": membros, "users": usuarios,
    }
    versao = hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()
    return {"versao": versao, "dados": dados}


def _validar(nomes: list[str]) -> None:
    if len({n.casefold() for n in nomes}) != len(nomes):
        raise crm_erros.Invalido("Já existe um grupo ou subdivisão com esse nome.")
    for nome in nomes:
        if not nome or nome.strip() != nome or len(nome) > 80 or nome in {"__proto__", "constructor", "prototype"}:
            raise crm_erros.Invalido("Escolha um nome válido de até 80 caracteres.")


def _grupos(conn: sqlite3.Connection, dados: Grupos, agora: str) -> dict[str, str]:
    ids = dict(conn.execute("SELECT nome, id FROM teams"))
    _validar(dados.groups)
    nomes = set(dados.groups)
    usados = set(ids) | dados.members.keys() | dados.subdivisions.keys() | dados.tags.keys()
    if not usados <= nomes or not set(dados.membership.values()) <= nomes:
        raise crm_erros.Invalido("Grupo ausente. Atualize a lista antes de tentar novamente.")
    for nome in dados.groups:
        divisoes = dados.subdivisions.get(nome, [])
        if nome not in ids and not divisoes:
            raise crm_erros.Invalido("Informe a primeira subdivisão do grupo.")
        _validar(divisoes)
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


def _perfis(conn: sqlite3.Connection, dados: Grupos, ids: dict[str, str]) -> None:
    existentes = {r[0] for r in conn.execute("SELECT id FROM profiles")}
    if dados.subdivisionMembership.keys() - dados.membership.keys():
        raise crm_erros.Invalido("Selecione o grupo da subdivisão.")
    for pid, grupo in dados.membership.items():
        divisao = dados.subdivisionMembership.get(pid)
        if pid not in existentes or (divisao is not None and divisao not in dados.subdivisions.get(grupo, [])):
            raise crm_erros.Invalido("O perfil ou a subdivisão não existe mais. Atualize a lista.")
        conn.execute("""
            INSERT INTO profile_groups (profile_id, equipe_id, subdivisao) VALUES (?, ?, ?)
            ON CONFLICT(profile_id) DO UPDATE SET equipe_id=excluded.equipe_id, subdivisao=excluded.subdivisao
        """, (pid, ids[grupo], divisao))


def _membros(conn: sqlite3.Connection, dados: Grupos, ids: dict[str, str], agora: str, ator: dict) -> None:
    pessoas_por_email = dict(conn.execute("SELECT email, id FROM people"))
    contatos = {}
    for u in dados.users:
        email = pessoas.normalizar_email(u.email)
        if email in contatos:
            raise crm_erros.Invalido("Há contatos com o mesmo e-mail.")
        contatos[email] = u.id
        conn.execute("""
            INSERT INTO group_contacts (id, nome, email) VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET nome=excluded.nome, email=excluded.email
        """, (u.id, u.name.strip(), email))
    membros, outros = set(), set()
    for grupo, lista in dados.members.items():
        for membro in lista:
            email = pessoas.normalizar_email(membro.email)
            if email in pessoas_por_email:
                membros.add((ids[grupo], pessoas_por_email[email]))
            elif email in contatos:
                outros.add((ids[grupo], contatos[email]))
            else:
                raise crm_erros.Invalido("Cadastre o membro antes de associá-lo ao grupo.")
    anteriores = {tuple(r) for r in conn.execute("SELECT equipe_id, pessoa_id FROM team_members")}
    for pid in {pid for _, pid in anteriores ^ membros}:
        if pid != ator.get("id"):
            proteger_conta(ator, pessoas.obter(conn, pid))
    pendentes = {tuple(r) for r in conn.execute("SELECT equipe_id, contato_id FROM team_contacts")}
    conn.executemany("DELETE FROM team_members WHERE equipe_id=? AND pessoa_id=?", anteriores - membros)
    conn.executemany("DELETE FROM team_contacts WHERE equipe_id=? AND contato_id=?", pendentes - outros)
    for equipe, pessoa in membros - anteriores:
        planos.conferir_equipe(conn, equipe, pessoa)
        conn.execute("INSERT INTO team_members (equipe_id, pessoa_id, criado_em) VALUES (?, ?, ?)",
                     (equipe, pessoa, agora))
    conn.executemany(
        "INSERT INTO team_contacts (equipe_id, contato_id, criado_em) VALUES (?, ?, ?)",
        [(e, c, agora) for e, c in outros - pendentes],
    )


@router.get("")
def ler(resposta: Response, pessoa: Pessoa):
    resposta.headers["Cache-Control"] = "no-store"
    with database.get_db() as conn:
        conn.execute("BEGIN")
        estado = _ler(conn, pessoa["id"])
        if acesso_perfis.e_admin(pessoa):
            return estado
        ctx = acesso_perfis.contexto(conn, pessoa)
        pastas = ctx["pastas"]
        dados = estado["dados"]
        dados["gruposGerenciados"] = sorted(acesso_perfis.grupos_gerenciados(conn, pessoa).values())
        dados["groups"] = [g for g in dados["groups"] if g in pastas]
        dados["somenteSubgrupos"] = [g for g in pastas if None not in pastas[g]]
        dados["subdivisions"] = {g: [s for s in dados["subdivisions"].get(g, [])
                                     if acesso_perfis.permite_pasta(pastas, g, s)] for g in pastas}
        dados["tags"] = {g: dados["tags"].get(g, []) for g in pastas if None in pastas[g]}
        membros = {}
        for g in pastas:
            membros[g] = []
            for m in dados["members"].get(g, []):
                subs = [s for s in m.get("subgrupos", []) if s in dados["subdivisions"][g]]
                if None in pastas[g] or subs:
                    membros[g].append({**m, "subgrupos": subs})
        dados["members"] = membros
        emails = {m["email"] for lista in membros.values() for m in lista}
        dados["users"] = [u for u in dados["users"] if u["email"] in emails]
        for campo in ("membership", "subdivisionMembership"):
            dados[campo] = {pid: v for pid, v in dados[campo].items() if pid in ctx["visiveis"]}
        estado["versao"] = hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()
        return estado


@router.put("")
def salvar(pedido: Alteracao, pessoa: Pessoa):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            anterior = _ler(conn, pessoa["id"])
            if pedido.versao != anterior["versao"]:
                raise crm_erros.Conflito("Os grupos mudaram em outra sessão. Confira a lista atualizada e tente novamente.")
            agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
            try:
                pasta_pessoal.preparar_gravacao(conn, pedido.dados, pessoa["id"])
                ids = _grupos(conn, pedido.dados, agora)
                _perfis(conn, pedido.dados, ids)
                if conn.execute("""
                    SELECT 1 FROM profile_groups g LEFT JOIN team_layout l ON l.equipe_id=g.equipe_id
                    WHERE g.subdivisao IS NOT NULL AND NOT EXISTS (SELECT 1 FROM json_each(l.subdivisoes) WHERE value=g.subdivisao)
                """).fetchone():
                    raise crm_erros.Invalido("Mova os perfis antes de remover a subdivisão.")
                _membros(conn, pedido.dados, ids, agora, pessoa)
                conn.execute("""DELETE FROM team_members WHERE raiz=0 AND NOT EXISTS (
                    SELECT 1 FROM team_member_subdivisions s WHERE s.equipe_id=team_members.equipe_id
                    AND s.pessoa_id=team_members.pessoa_id)""")
            except sqlite3.IntegrityError as erro:
                raise crm_erros.Conflito("Grupo ou contato já cadastrado. Atualize a lista.") from erro
            return _ler(conn, pessoa["id"])

class DestinoDePessoa(BaseModel):
    pessoa_id: str
    grupo: str
    subgrupo: str | None = None
    gerenciar: bool | None = None


@router.post("/membros")
def adicionar_membro(destino: DestinoDePessoa, pessoa: Pessoa):
    with crm_erros.traduzindo():
        with database.get_db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if not acesso_perfis.e_admin(pessoa) and (
                not acesso_perfis.gerencia_grupo(conn, pessoa, destino.grupo) or destino.gerenciar is not None
            ):
                raise crm_erros.Proibido("Adicione pessoas somente aos grupos que você gerencia.")
            alvo = pessoas.obter(conn, destino.pessoa_id)
            if not acesso_perfis.e_admin(pessoa) and alvo["papel"] not in ("essencial", "operador", "leitor"):
                raise crm_erros.Proibido("Admin ou Usuário Pro deve adicionar esse tipo de conta.")
            if not alvo["ativo"]:
                raise crm_erros.Invalido("Esta pessoa está inativa.")
            if destino.gerenciar is not None and (destino.subgrupo is not None or alvo["papel"] != "plus"):
                raise crm_erros.Invalido("A gestão só pode ser delegada a uma conta Plus na raiz do grupo.")
            if destino.pessoa_id != pessoa.get("id"):
                proteger_conta(pessoa, alvo)
            agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
            grupo = conn.execute("""
                SELECT t.id, l.subdivisoes FROM teams t LEFT JOIN team_layout l ON l.equipe_id=t.id
                WHERE t.nome=?
            """, (destino.grupo,)).fetchone()
            if not grupo or (destino.subgrupo is not None and
                             destino.subgrupo not in json.loads(grupo["subdivisoes"] or "[]")):
                raise crm_erros.Invalido("Grupo ou subgrupo indisponível.")
            ids = (grupo["id"], destino.pessoa_id)
            planos.conferir_equipe(conn, *ids, delegando_plus=destino.gerenciar is True)
            conn.execute("""
                INSERT INTO team_members (equipe_id,pessoa_id,criado_em,raiz) VALUES (?,?,?,?)
                ON CONFLICT(equipe_id,pessoa_id) DO UPDATE SET raiz=MAX(raiz,excluded.raiz)
            """, (*ids, agora, int(destino.subgrupo is None)))
            if destino.gerenciar is not None:
                conn.execute("UPDATE team_members SET papel=? WHERE equipe_id=? AND pessoa_id=?",
                             ("dono" if destino.gerenciar else "membro", *ids))
            if destino.subgrupo is not None:
                conn.execute("""
                    INSERT INTO team_member_subdivisions VALUES (?,?,?) ON CONFLICT DO NOTHING
                """, (*ids, destino.subgrupo))
            if acesso_perfis.e_admin(pessoa):
                return _ler(conn, pessoa["id"])
        return ler(Response(), pessoa)


class MudancaDePerfil(BaseModel):
    profile_id: str
    grupo: str
    subgrupo: str | None = None


@router.post("/mover-perfil")
def mover_perfil(pedido: MudancaDePerfil, pessoa: Pessoa):
    from .subdivisoes_perfis import obter_destino

    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        if not acesso_perfis.pode_editar_perfil(conn, pessoa, pedido.profile_id) or not acesso_perfis.gerencia_grupo(conn, pessoa, pedido.grupo):
            raise crm_erros.Proibido("Mova perfis apenas entre grupos que você gerencia.")
        equipe_id, sub = obter_destino(conn, pedido.grupo, pedido.subgrupo)
        conn.execute("UPDATE profile_groups SET equipe_id=?, subdivisao=? WHERE profile_id=?",
                     (equipe_id, sub, pedido.profile_id))
    return {"ok": True}


class AcaoNaPasta(BaseModel):
    versao: str
    grupo: str
    sub: str | None = None
    acao: Literal["editar", "excluir", "remover"]
    nome: str = ""
    email: str = ""
    destino: tuple[str, str] | None = None


def _remover_vinculo(conn, equipe, pedido, ator):
    email = pessoas.normalizar_email(pedido.email)
    pessoa = conn.execute("SELECT id FROM people WHERE email=?", (email,)).fetchone()
    if pessoa:
        pid = pessoa[0]
        if pid != ator["id"]:
            proteger_conta(ator, pessoas.obter(conn, pid))
        if pedido.sub is None:
            conn.execute("UPDATE team_members SET raiz=0 WHERE equipe_id=? AND pessoa_id=?", (equipe, pid))
        else:
            conn.execute("DELETE FROM team_member_subdivisions WHERE equipe_id=? AND pessoa_id=? AND subdivisao=?",
                         (equipe, pid, pedido.sub))
        conn.execute("""DELETE FROM team_members WHERE equipe_id=? AND pessoa_id=? AND raiz=0 AND NOT EXISTS
            (SELECT 1 FROM team_member_subdivisions WHERE equipe_id=? AND pessoa_id=?)""", (equipe, pid, equipe, pid))
    if pedido.sub is None:
        conn.execute("""DELETE FROM team_contacts WHERE equipe_id=? AND contato_id IN
            (SELECT id FROM group_contacts WHERE email=?)""", (equipe, email))


def _alterar_pasta(conn, pedido, dados, equipe, ator):
    grupo, sub = pedido.grupo, pedido.sub
    subs = dados["subdivisions"].get(grupo, [])
    if pedido.acao == "remover":
        _remover_vinculo(conn, equipe, pedido, ator)
        return
    nome = pedido.nome.strip()
    if pedido.acao == "editar":
        nomes = dados["groups"] if sub is None else subs
        _validar([nome if n == (sub or grupo) else n for n in nomes])
        if sub is None:
            conn.execute("UPDATE teams SET nome=? WHERE id=?", (nome, equipe))
        else:
            conn.execute("UPDATE profile_groups SET subdivisao=? WHERE equipe_id=? AND subdivisao=?", (nome, equipe, sub))
            conn.execute("UPDATE team_member_subdivisions SET subdivisao=? WHERE equipe_id=? AND subdivisao=?", (nome, equipe, sub))
    else:
        for (pid,) in conn.execute("""SELECT pessoa_id FROM team_members WHERE equipe_id=? AND
            (? IS NULL OR pessoa_id IN (SELECT pessoa_id FROM team_member_subdivisions WHERE equipe_id=? AND subdivisao=?))""",
                                   (equipe, sub, equipe, sub)):
            if pid != ator["id"]:
                proteger_conta(ator, pessoas.obter(conn, pid))
        filtro = "equipe_id=? AND (? IS NULL OR subdivisao=?)"
        if conn.execute("SELECT 1 FROM profile_groups WHERE " + filtro, (equipe, sub, sub)).fetchone():
            from .subdivisoes_perfis import obter_destino
            if not pedido.destino or (pedido.destino[0] == grupo and sub in (None, pedido.destino[1])):
                raise crm_erros.Invalido("Escolha outra subdivisão para receber os perfis.")
            destino = obter_destino(conn, *pedido.destino)
            conn.execute("UPDATE profile_groups SET equipe_id=?, subdivisao=? WHERE " + filtro, (*destino, equipe, sub, sub))
        if sub is None:
            conn.execute("DELETE FROM teams WHERE id=?", (equipe,))
        else:
            conn.execute("DELETE FROM team_member_subdivisions WHERE equipe_id=? AND subdivisao=?", (equipe, sub))
            conn.execute("""DELETE FROM team_members WHERE equipe_id=? AND raiz=0 AND pessoa_id NOT IN
                (SELECT pessoa_id FROM team_member_subdivisions WHERE equipe_id=?)""", (equipe, equipe))
    if sub is not None:
        novas = [nome if s == sub else s for s in subs if s != sub or pedido.acao == "editar"]
        conn.execute("UPDATE team_layout SET subdivisoes=? WHERE equipe_id=?", (json.dumps(novas), equipe))
    elif grupo == GERAL and (pedido.acao == "excluir" or nome != GERAL):
        conn.execute("INSERT OR IGNORE INTO grupos_padrao_ocultos(nome) VALUES (?)", (GERAL,))
    for link in conn.execute("SELECT id,ref_id FROM task_links WHERE kind='grupo'").fetchall():
        pasta, divisao = json.loads(link["ref_id"])
        if pasta != grupo or (sub is not None and sub != divisao):
            continue
        if pedido.acao == "excluir":
            conn.execute("DELETE FROM task_links WHERE id=?", (link["id"],))
        else:
            path = [nome, divisao] if sub is None else [grupo, nome]
            conn.execute("UPDATE task_links SET ref_id=?,rotulo=? WHERE id=?",
                         (json.dumps(path, ensure_ascii=False, separators=(",", ":")), " / ".join(filter(None, path)), link["id"]))


@router.post("/acao")
def gerenciar_pasta(pedido: AcaoNaPasta, pessoa: Pessoa):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            estado = _ler(conn, pessoa["id"])
            if pedido.versao != estado["versao"]:
                raise crm_erros.Conflito("Os grupos mudaram. Confira a lista e tente novamente.")
            dados = estado["dados"]
            if pedido.grupo not in dados["groups"] or (pedido.sub is not None and
                    pedido.sub not in dados["subdivisions"].get(pedido.grupo, [])):
                raise crm_erros.Invalido("Grupo ou subdivisão indisponível.")
            if pedido.grupo == GERAL:
                conn.execute("INSERT OR IGNORE INTO teams (id,nome,criado_em) VALUES (?,?,?)",
                             (str(uuid.uuid4()), GERAL, datetime.datetime.now(datetime.timezone.utc).isoformat()))
            equipe = conn.execute("SELECT id FROM teams WHERE nome=?", (pedido.grupo,)).fetchone()[0]
            _alterar_pasta(conn, pedido, dados, equipe, pessoa)
            return _ler(conn, pessoa["id"])


class NovoGrupo(BaseModel):
    nome: str
    primeira: str


@router.post("", status_code=201)
def novo_grupo(pedido: NovoGrupo, pessoa: Pessoa):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        acesso_perfis.exigir_admin(pessoa)
        nome, primeira = pedido.nome.strip(), pedido.primeira.strip()
        _validar([nome])
        _validar([primeira])
        conn.execute("BEGIN IMMEDIATE")
        if nome.casefold() in {r[0].casefold() for r in conn.execute("SELECT nome FROM teams")}:
            raise crm_erros.Conflito("Já existe um grupo com esse nome.")
        equipe = str(uuid.uuid4())
        agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn.execute("INSERT INTO teams(id,nome,criado_em) VALUES(?,?,?)", (equipe, nome, agora))
        conn.execute("INSERT INTO team_layout(equipe_id,subdivisoes,tags) VALUES(?,?,'[]')", (equipe,json.dumps([primeira])))
        if not pessoa.get("virtual"):
            conn.execute("INSERT INTO team_members(equipe_id,pessoa_id,papel,criado_em,raiz) VALUES(?,?,'dono',?,1)",
                         (equipe,pessoa["id"],agora))
        return {"nome":nome}
