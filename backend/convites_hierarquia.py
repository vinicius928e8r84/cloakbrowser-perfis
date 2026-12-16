import json
import secrets
import sqlite3

from fastapi import APIRouter, Body, Depends

from . import acesso_perfis, amigos, crm_erros, crm_identidade, database, pessoas, planos
from .crm_gestao_routes import conferir_atribuicao, proteger_conta

router = APIRouter(prefix="/api/convidados/privilegiados")


@router.get("")
def listar(ator=Depends(crm_identidade.pessoa_atual)):
    if ator["papel"] in ("plus", "admin") and not ator.get("virtual"):
        with database.get_db() as conn:
            gerenciados = acesso_perfis.grupos_para_convite(conn, ator)
            return [dict(r) for r in conn.execute("""
                SELECT c.nome, c.email, c.papel, c.codigo, g.equipe_id, 'pendente' AS estado, 1 AS podeCancelar
                FROM convites_privilegiados c JOIN convites_de_grupo g ON c.codigo=g.codigo WHERE c.criador=?
            """, (ator["id"],)) if r["equipe_id"] in gerenciados]
    if ator.get("virtual") or not acesso_perfis.e_admin(ator):
        return []
    with database.get_db() as conn:
        itens = [dict(r) for r in conn.execute("""
            SELECT c.*, 'pendente' AS estado, p.dados, a.nome AS autor_nome, g.codigo IS NOT NULL AS podeCancelar,
                   a.email AS autor_email, a.papel AS autor_papel
            FROM convites_privilegiados c LEFT JOIN permissoes_convite p ON c.codigo=p.codigo
            LEFT JOIN people a ON a.id = c.criador
            LEFT JOIN convites_de_grupo g ON c.codigo=g.codigo
        """)]
        itens.extend(dict(r) for r in conn.execute("""
            SELECT u.nome, u.email, u.papel, 'cadastrado' AS estado, p.dados, c.codigo, c.criador,
                   a.nome AS autor_nome, a.email AS autor_email, a.papel AS autor_papel
            FROM people u LEFT JOIN permissoes_usuario p ON p.pessoa_id = u.id
            LEFT JOIN convidados_cadastrados c ON c.pessoa_id = u.id
            LEFT JOIN people a ON a.id = c.criador
            WHERE c.pessoa_id IS NOT NULL OR p.pessoa_id IS NOT NULL
        """))
    for item in itens:
        autor = {campo: item.pop("autor_" + campo) for campo in ("nome", "email", "papel")}
        item["convidadoPor"] = autor if autor["nome"] else None
        dados = item.pop("dados")
        if dados:
            item["permissoes"] = json.loads(dados)
        permitido = item["papel"] in ("operador", "plus", "essencial") or (ator["papel"] == "fundador" and item["papel"] == "admin")
        item["gerenciavel"] = permitido and not item.get("podeCancelar")
        if item["estado"] == "pendente" and not permitido and item["criador"] != ator["id"]:
            item["codigo"] = None
        item.pop("criador", None)
    return itens


@router.post("", status_code=201)
def criar(dados: dict = Body(...), ator=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        grupo = dados.get("grupo")
        if not grupo:
            acesso_perfis.exigir_admin_de_contas(ator)
        papel = dados.get("papel")
        if ator.get("virtual"):
            raise crm_erros.Proibido("Entre com sua conta para convidar.")
        if papel not in ("fundador", "admin", "operador", "plus", "essencial"):
            raise crm_erros.Invalido("Escolha um tipo de conta válido.")
        conferir_atribuicao(ator, papel)
        email = pessoas.normalizar_email(dados.get("email"))
        nome = (dados.get("nome") or "").strip()
        if not grupo and not 0 < len(nome) <= 120:
            raise crm_erros.Invalido("Informe o nome.")
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            equipe = None
            cadastrado = pessoas.por_email(conn, email)
            if grupo:
                equipe = next((eid for eid, nome_grupo in acesso_perfis.grupos_para_convite(conn, ator).items()
                               if nome_grupo == grupo), None)
                if not equipe or papel != "operador":
                    raise crm_erros.Proibido("Convide membros somente para os grupos que você gerencia.")
                if not cadastrado or not cadastrado["ativo"]:
                    raise crm_erros.Invalido("O membro precisa ter uma conta ativa no Clocap.")
                amigos.exigir_amizade(conn, ator, cadastrado["id"])
                nome = cadastrado["nome"]
                if conn.execute("SELECT 1 FROM team_members WHERE equipe_id=? AND pessoa_id=? AND raiz=1",
                                (equipe, cadastrado["id"])).fetchone():
                    raise crm_erros.Conflito("A pessoa já é membro deste grupo.")
                planos.conferir_equipe(conn, equipe, cadastrado["id"])
            if (not equipe and cadastrado) or conn.execute("SELECT 1 FROM convites_privilegiados WHERE email=?", (email,)).fetchone():
                raise crm_erros.Conflito("Este e-mail já está cadastrado.")
            while True:
                valor = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
                if valor.isalpha() or valor.isdigit():
                    continue
                codigo = valor[:4] + "-" + valor[4:]
                try:
                    conn.execute("INSERT INTO convites_privilegiados VALUES (?,?,?,?,?)",(email,nome,papel,codigo,ator["id"]))
                    break
                except sqlite3.IntegrityError:
                    continue
            if papel == "operador" and not equipe:
                conn.execute("INSERT INTO permissoes_convite VALUES (?,?)", (codigo, dados_permissoes(email, dados.get("permissoes"))))
            if equipe:
                conn.execute("INSERT INTO convites_de_grupo VALUES (?, ?)", (codigo, equipe))
            conn.commit()
        return {"email":email,"nome":nome,"papel":papel,"codigo":codigo,"permissoes":dados.get("permissoes"),
                "estado": "pendente", "podeCancelar": bool(equipe),
                "convidadoPor": {campo: ator[campo] for campo in ("nome", "email", "papel")}}


@router.delete("/{codigo}")
def cancelar(codigo: str, ator=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        alvo = conn.execute("""SELECT c.criador, g.equipe_id FROM convites_privilegiados c
            JOIN convites_de_grupo g ON c.codigo=g.codigo WHERE c.codigo=?""", (codigo,)).fetchone()
        if not alvo or (ator["papel"] != "fundador" and (
            alvo["criador"] != ator["id"] or alvo["equipe_id"] not in acesso_perfis.grupos_para_convite(conn, ator)
        )):
            raise crm_erros.NaoEncontrado("Convite não encontrado.")
        conn.execute("DELETE FROM convites_privilegiados WHERE codigo=?", (codigo,))
    return {"ok": True}


@router.get("/grupos/recebidos")
def recebidos(ator=Depends(crm_identidade.pessoa_atual)):
    if ator.get("virtual"):
        return []
    with database.get_db() as conn:
        return [dict(r) for r in conn.execute("""
            SELECT c.codigo, t.nome AS grupo, p.nome AS convidado_por
            FROM convites_privilegiados c JOIN convites_de_grupo g ON g.codigo=c.codigo
            JOIN teams t ON t.id=g.equipe_id JOIN people p ON p.id=c.criador WHERE c.email=?
        """, (ator["email"],))]


@router.post("/grupos/{codigo}/aceitar")
def aceitar_grupo(codigo: str, ator=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        if ator.get("virtual"):
            raise crm_erros.Proibido("Entre com sua conta para aceitar.")
        conn.execute("BEGIN IMMEDIATE")
        convite = conn.execute("""
            SELECT g.equipe_id, c.criador FROM convites_de_grupo g JOIN convites_privilegiados c ON c.codigo=g.codigo
            WHERE c.codigo=? AND c.email=?
        """, (codigo, ator["email"])).fetchone()
        if not convite:
            raise crm_erros.NaoEncontrado("Convite não encontrado.")
        criador = pessoas.obter(conn, convite["criador"])
        equipe = convite["equipe_id"]
        if not criador["ativo"] or equipe not in acesso_perfis.grupos_para_convite(conn, criador):
            raise crm_erros.Proibido("O convite perdeu acesso ao grupo. Peça um novo convite.")
        amigos.exigir_amizade(conn, criador, ator["id"])
        conn.execute("DELETE FROM convites_privilegiados WHERE codigo=?", (codigo,))
        planos.conferir_equipe(conn, equipe, ator["id"])
        conn.execute("""INSERT INTO team_members(equipe_id,pessoa_id,criado_em,raiz)
            VALUES (?,?,datetime('now'),1) ON CONFLICT(equipe_id,pessoa_id) DO UPDATE SET raiz=1""",
                     (equipe, ator["id"]))
    return {"ok": True}


@router.post("/aceitar", status_code=201)
def aceitar(dados: dict = Body(...)):
    from . import crm_sessao_routes
    with crm_erros.traduzindo():
        email = pessoas.normalizar_email(dados.get("email"))
        chave = "convite:" + email
        crm_sessao_routes._conferir_limite(chave)
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            linha = conn.execute("SELECT * FROM convites_privilegiados WHERE email=?", (email,)).fetchone()
            codigo = str(dados.get("codigo") or "").upper().strip()
            if not linha or not secrets.compare_digest(linha["codigo"].encode(), codigo.encode()):
                crm_sessao_routes._registrar_tentativa(chave)
                raise crm_erros.Invalido("E-mail ou código inválido.")
            senha = dados.get("senha")
            if not isinstance(senha, str) or not 10 <= len(senha) <= 200:
                raise crm_erros.Invalido("Use uma senha de 10 a 200 caracteres.")
            nome = dados.get("nome", linha["nome"])
            if not isinstance(nome, str):
                raise crm_erros.Invalido("Informe o nome.")
            regras = conn.execute("SELECT dados FROM permissoes_convite WHERE codigo=?", (codigo,)).fetchone()
            grupo = conn.execute("SELECT equipe_id FROM convites_de_grupo WHERE codigo=?", (codigo,)).fetchone()
            if grupo:
                raise crm_erros.Proibido("Entre com sua conta para aceitar o convite do grupo.")
            conn.execute("DELETE FROM convites_privilegiados WHERE email=?", (email,))
            pessoa = pessoas.criar(conn, nome, email, linha["papel"], senha, confirmar=False)
            conn.execute("""INSERT INTO convidados_cadastrados (pessoa_id, codigo, criador)
                            VALUES (?, ?, (SELECT id FROM people WHERE id = ?))""",
                         (pessoa["id"], codigo, linha["criador"]))
            if regras:
                conn.execute("INSERT INTO permissoes_usuario VALUES (?,?)", (pessoa["id"], regras[0]))
            conn.commit()
            return pessoa


def dados_permissoes(email, regras):
    if not isinstance(regras, dict) or not isinstance(regras.get("acessos"), list):
        raise crm_erros.Invalido("Registre as permissões do usuário.")
    valores = regras["acessos"]
    if not all(isinstance(v, str) and len(v) <= 100 for v in valores):
        raise crm_erros.Invalido("Permissões inválidas.")
    dados = {"email": email, "papel": "operador", "acessos": valores, "registradoEm": regras.get("registradoEm")}
    return json.dumps(dados)


@router.put("/permissoes")
def editar(dados: dict = Body(...), ator=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(ator)
        if ator.get("virtual"):
            raise crm_erros.Proibido("Entre com sua conta.")
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if dados.get("email"):
                email = pessoas.normalizar_email(dados["email"])
                alvo = pessoas.por_email(conn, email)
                if not alvo or alvo["papel"] != "operador":
                    raise crm_erros.Proibido("Selecione uma conta de usuário.")
                proteger_conta(ator, alvo)
                conn.execute("INSERT OR REPLACE INTO permissoes_usuario VALUES (?,?)",
                             (alvo["id"], dados_permissoes(email, dados.get("permissoes"))))
                conn.commit()
                return {"ok": True}
            linha = conn.execute("SELECT * FROM convites_privilegiados WHERE codigo=?", (dados.get("codigo"),)).fetchone()
            if not linha or linha["papel"] != "operador":
                raise crm_erros.Proibido("Selecione um convite de usuário.")
            conn.execute("INSERT OR REPLACE INTO permissoes_convite VALUES (?,?)",
                         (linha["codigo"], dados_permissoes(linha["email"], dados.get("permissoes"))))
            conn.commit()
        return {"ok": True}
