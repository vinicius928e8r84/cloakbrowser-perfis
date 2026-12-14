import json
import secrets
import sqlite3

from fastapi import APIRouter, Body, Depends

from . import acesso_perfis, crm_erros, crm_identidade, database, pessoas
from .crm_gestao_routes import conferir_atribuicao, proteger_conta

router = APIRouter(prefix="/api/convidados/privilegiados")


@router.get("")
def listar(ator=Depends(crm_identidade.pessoa_atual)):
    if ator.get("virtual") or not acesso_perfis.e_admin(ator):
        return []
    with database.get_db() as conn:
        itens = [dict(r) for r in conn.execute("""
            SELECT c.*, 'pendente' AS estado, p.dados, a.nome AS autor_nome,
                   a.email AS autor_email, a.papel AS autor_papel
            FROM convites_privilegiados c LEFT JOIN permissoes_convite p ON c.codigo=p.codigo
            LEFT JOIN people a ON a.id = c.criador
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
        item["gerenciavel"] = permitido
        if item["estado"] == "pendente" and not permitido and item["criador"] != ator["id"]:
            item["codigo"] = None
        item.pop("criador", None)
    return itens


@router.post("", status_code=201)
def criar(dados: dict = Body(...), ator=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(ator)
        papel = dados.get("papel")
        if ator.get("virtual"):
            raise crm_erros.Proibido("Entre com sua conta para convidar.")
        if papel not in ("fundador", "admin", "operador", "plus", "essencial"):
            raise crm_erros.Invalido("Escolha um tipo de conta válido.")
        conferir_atribuicao(ator, papel)
        email = pessoas.normalizar_email(dados.get("email"))
        nome = (dados.get("nome") or "").strip()
        if not 0 < len(nome) <= 120:
            raise crm_erros.Invalido("Informe o nome.")
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if pessoas.por_email(conn,email) or conn.execute("SELECT 1 FROM convites_privilegiados WHERE email=?", (email,)).fetchone():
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
            if papel == "operador":
                conn.execute("INSERT INTO permissoes_convite VALUES (?,?)", (codigo, dados_permissoes(email, dados.get("permissoes"))))
            conn.commit()
        return {"email":email,"nome":nome,"papel":papel,"codigo":codigo,"permissoes":dados.get("permissoes"),
                "convidadoPor": {campo: ator[campo] for campo in ("nome", "email", "papel")}}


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
