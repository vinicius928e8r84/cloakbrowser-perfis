from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from . import crm_erros, crm_identidade, database, metas

router = APIRouter()


@router.get("/api/metas")
def listar_metas(
    periodo: str | None = None,
    equipe_id: str | None = None,
    responsavel_id: str | None = None,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            itens = metas.listar(conn, pessoa, periodo, equipe_id, responsavel_id)
    return {"itens": itens, "proximo": None}


@router.post("/api/metas", status_code=201)
def criar_meta(dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return metas.criar(conn, pessoa, dados)


@router.get("/api/metas/{meta_id}")
def obter_meta(meta_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return metas.obter(conn, pessoa, meta_id)


@router.put("/api/metas/{meta_id}")
def atualizar_meta(
    meta_id: str, dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return metas.atualizar(conn, pessoa, meta_id, dados)


@router.get("/api/metas/{meta_id}/progresso")
def historico(
    meta_id: str,
    desde: str | None = None,
    limite: int = 50,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            itens = metas.historico(conn, pessoa, meta_id, desde, limite)
    return {"itens": itens, "proximo": None}


@router.post("/api/metas/{meta_id}/progresso", status_code=201)
def lancar_progresso(
    meta_id: str, dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return metas.lancar_progresso(
                conn, pessoa, meta_id, dados.get("valor"), dados.get("observacao")
            )
