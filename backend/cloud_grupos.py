import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from . import acesso_perfis, crm_erros, database, grupos_painel, pasta_pessoal
from .cloud_api import conta_de_grupos
from .grupos_layout import validar_nomes
from .grupos_leitura import ler_grupos
from .subdivisoes_perfis import obter_destino

router = APIRouter(prefix="/cloud-api/v1")
ContaGrupos = Annotated[dict, Depends(conta_de_grupos)]


class Nome(BaseModel):
    nome: str = Field(min_length=1, max_length=80)


class RenomearDivisao(Nome):
    novo_nome: str = Field(min_length=1, max_length=80)


class Destino(BaseModel):
    grupo_id: str
    divisao: str = Field(min_length=1, max_length=80)


def obter_grupo(conn, gid):
    linha = conn.execute("""
        SELECT t.id,t.nome,l.subdivisoes FROM teams t LEFT JOIN team_layout l ON l.equipe_id=t.id
        WHERE t.id=?
    """, (gid,)).fetchone()
    if not linha:
        raise HTTPException(404, "Grupo não encontrado.")
    return {"id": linha["id"], "nome": linha["nome"], "divisoes": json.loads(linha["subdivisoes"] or "[]")}


@router.get("/grupos")
def listar_grupos(pessoa: ContaGrupos):
    with database.get_db() as conn:
        return [{"id": row["id"], "nome": row["nome"], "divisoes": json.loads(row["subdivisoes"] or "[]")}
                for row in conn.execute("""SELECT t.id,t.nome,l.subdivisoes FROM teams t
                    LEFT JOIN team_layout l ON l.equipe_id=t.id ORDER BY t.nome""")]


@router.post("/grupos", status_code=201)
def criar_grupo(pedido: grupos_painel.NovoGrupo, pessoa: ContaGrupos):
    return grupos_painel.novo_grupo(pedido, pessoa)


@router.get("/grupos/{gid}/perfis")
def perfis_no_grupo(gid: str, pessoa: ContaGrupos, divisao: str | None = None):
    with database.get_db() as conn:
        conn.execute("BEGIN")
        grupo = obter_grupo(conn, gid)
        if divisao is not None and divisao not in grupo["divisoes"]:
            raise HTTPException(404, "Divisão não encontrada.")
        return [dict(r) for r in conn.execute("""
            SELECT p.id,p.name,g.subdivisao AS divisao FROM profiles p
            LEFT JOIN profile_groups g ON g.profile_id=p.id
            WHERE p.archived_at IS NULL AND NOT EXISTS (SELECT 1 FROM personal_profiles pp WHERE pp.profile_id=p.id)
            AND (g.equipe_id=? OR (g.equipe_id IS NULL AND ?='Geral')) AND (? IS NULL OR g.subdivisao=?)
            ORDER BY p.name,p.id
        """, (gid, grupo["nome"], divisao, divisao))]


def alterar(gid, pessoa, acao, divisao=None, nome=""):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        grupo = obter_grupo(conn, gid)
        if divisao is not None and divisao not in grupo["divisoes"]:
            raise HTTPException(404, "Divisão não encontrada.")
        if acao == "excluir" and divisao is None and grupo["nome"] == grupos_painel.GERAL:
            implicito = conn.execute("""SELECT 1 FROM profiles p WHERE
                NOT EXISTS (SELECT 1 FROM profile_groups g WHERE g.profile_id=p.id) AND
                NOT EXISTS (SELECT 1 FROM personal_profiles pp WHERE pp.profile_id=p.id) LIMIT 1""").fetchone()
            if implicito:
                raise crm_erros.Invalido("Mova os perfis antes de excluir o grupo.")
        estado = ler_grupos(conn, pessoa["id"])
        pedido = grupos_painel.AcaoNaPasta(versao=estado["versao"], grupo=grupo["nome"], sub=divisao, acao=acao, nome=nome)
        grupos_painel.alterar_pasta(conn, pedido, estado["dados"], gid, pessoa)
        return Response(status_code=204)


@router.patch("/grupos/{gid}", status_code=204)
def renomear_grupo(gid: str, pedido: Nome, pessoa: ContaGrupos):
    return alterar(gid, pessoa, "editar", nome=pedido.nome)


@router.delete("/grupos/{gid}", status_code=204)
def excluir_grupo(gid: str, pessoa: ContaGrupos):
    return alterar(gid, pessoa, "excluir")


@router.post("/grupos/{gid}/divisoes", status_code=201)
def criar_divisao(gid: str, pedido: Nome, pessoa: ContaGrupos):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        grupo = obter_grupo(conn, gid)
        divisoes = [*grupo["divisoes"], pedido.nome.strip()]
        validar_nomes(divisoes)
        conn.execute("""INSERT INTO team_layout(equipe_id,subdivisoes,tags) VALUES(?,?,'[]')
                        ON CONFLICT(equipe_id) DO UPDATE SET subdivisoes=excluded.subdivisoes""",
                     (gid, json.dumps(divisoes)))
        return {"nome": divisoes[-1]}


@router.patch("/grupos/{gid}/divisoes", status_code=204)
def renomear_divisao(gid: str, pedido: RenomearDivisao, pessoa: ContaGrupos):
    return alterar(gid, pessoa, "editar", pedido.nome, pedido.novo_nome)


@router.delete("/grupos/{gid}/divisoes", status_code=204)
def excluir_divisao(gid: str, nome: str, pessoa: ContaGrupos):
    return alterar(gid, pessoa, "excluir", nome)


@router.put("/perfis/{id}/grupo")
def mover_perfil(id: str, pedido: Destino, pessoa: ContaGrupos):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        ativo = conn.execute("SELECT 1 FROM profiles WHERE id=? AND archived_at IS NULL", (id,)).fetchone()
        if not ativo or not acesso_perfis.pode_ver_perfil(conn, pessoa, id):
            raise HTTPException(404, "Perfil não encontrado.")
        titular = pasta_pessoal.dono(conn, id)
        if (titular and titular != pessoa["id"]) or not acesso_perfis.pode_editar_perfil(conn, pessoa, id):
            raise HTTPException(403, "Sem permissão para mover este perfil.")
        grupo = obter_grupo(conn, pedido.grupo_id)
        equipe, sub = obter_destino(conn, grupo["nome"], pedido.divisao)
        if titular:
            conn.execute("DELETE FROM personal_profiles WHERE profile_id=?", (id,))
        conn.execute("""INSERT INTO profile_groups(profile_id,equipe_id,subdivisao) VALUES(?,?,?)
                        ON CONFLICT(profile_id) DO UPDATE SET equipe_id=excluded.equipe_id,subdivisao=excluded.subdivisao""",
                     (id, equipe, sub))
        return {"id": id, "grupo_id": equipe, "divisao": sub}
