from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from . import acesso_perfis, crm_erros, crm_identidade, database, gastos_de_api, planos

router = APIRouter()


class Loja(BaseModel):
    id: str
    nome: str


class Operacao(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    tipo: str = Field(max_length=80)
    nome: str = Field(min_length=1, max_length=200)
    vitrine: Loja | None = None
    checkout: Loja


def preparar_operacoes(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS operacoes_da_conta (
        pessoa TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        id TEXT NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (pessoa, id))""")


@router.get("/api/faturamento")
def faturamento(resposta: Response, pessoa=Depends(crm_identidade.pessoa_atual)):
    resposta.headers["Cache-Control"] = "no-store"
    plano = planos.da_conta(pessoa)
    with database.get_db() as conn:
        grupos = sorted(acesso_perfis.grupos_para_convite(conn, pessoa).values())
    return {
        "plano": plano, "admin": acesso_perfis.e_admin(pessoa), "conta": not pessoa.get("virtual", False),
        "limites": planos.LIMITES[plano], "grupos_de_convite": grupos,
    }


@router.get("/api/faturamento/gastos-apis")
def gastos(resposta: Response, pessoa: Annotated[dict, Depends(crm_identidade.pessoa_atual)]):
    resposta.headers["Cache-Control"] = "no-store"
    return gastos_de_api.resumo(pessoa["id"])


def titular(pessoa):
    if pessoa.get("virtual") or planos.da_conta(pessoa) == "essencial":
        raise crm_erros.Proibido("Operações estão disponíveis nos planos Plus e Pro, com login.")
    return pessoa["id"]


@router.get("/api/operacoes")
def listar(pessoa=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn:
        conta = titular(pessoa)
        preparar_operacoes(conn)
        return [Operacao.model_validate_json(r[0]) for r in conn.execute(
            "SELECT dados FROM operacoes_da_conta WHERE pessoa=? ORDER BY rowid", (conta,)
        )]


@router.put("/api/operacoes/{operacao_id}")
def salvar(operacao_id: str, dados: Operacao, pessoa=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conta = titular(pessoa)
        if dados.id != operacao_id:
            raise crm_erros.Invalido("Identificador de operação inválido.")
        conn.execute("BEGIN IMMEDIATE")
        preparar_operacoes(conn)
        if not conn.execute("SELECT 1 FROM operacoes_da_conta WHERE pessoa=? AND id=?", (conta, operacao_id)).fetchone():
            total = conn.execute("SELECT count(*) FROM operacoes_da_conta WHERE pessoa=?", (conta,)).fetchone()[0]
            planos.conferir_cota(planos.da_conta(pessoa), "operacoes", total)
        conn.execute("""INSERT INTO operacoes_da_conta VALUES (?, ?, ?)
            ON CONFLICT(pessoa, id) DO UPDATE SET dados=excluded.dados""", (conta, operacao_id, dados.model_dump_json()))
    return dados


@router.delete("/api/operacoes/{operacao_id}")
def excluir(operacao_id: str, pessoa=Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conta = titular(pessoa)
        preparar_operacoes(conn)
        conn.execute("DELETE FROM operacoes_da_conta WHERE pessoa=? AND id=?", (conta, operacao_id))
    return {"ok": True}
