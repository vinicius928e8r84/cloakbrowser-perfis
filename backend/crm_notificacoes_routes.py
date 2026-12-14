from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from . import acesso_perfis, automacoes_crm, crm_erros, crm_identidade, database, notificacoes

router = APIRouter()


@router.get("/api/notificacoes")
def listar_notificacoes(
    desde: str | None = None,
    limite: int = 50,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            automacoes_crm.executar(conn)
            return notificacoes.listar(conn, pessoa, desde, limite)


@router.post("/api/notificacoes/lidas")
def marcar_lidas(
    dados: dict = Body(default_factory=dict),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return notificacoes.marcar_lidas(conn, pessoa, dados.get("ate"))


@router.post("/api/automacoes/rodar")
def rodar_automacoes(pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            return automacoes_crm.executar(conn, ligado_agora=True)
