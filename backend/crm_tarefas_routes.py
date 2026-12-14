from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from . import crm_erros, crm_identidade, database, tarefas

router = APIRouter()


@router.get("/api/tarefas")
def listar_tarefas(
    estado: str | None = None,
    responsavel_id: str | None = None,
    equipe_id: str | None = None,
    perfil_id: str | None = None,
    prioridade: str | None = None,
    prazo_ate: str | None = None,
    busca: str | None = None,
    limite: int = 50,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            itens = tarefas.listar(
                conn, pessoa, estado, responsavel_id, equipe_id, perfil_id,
                prioridade, prazo_ate, busca, limite,
            )
    return {"itens": itens, "proximo": None}


@router.post("/api/tarefas", status_code=201)
def criar_tarefa(
    dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.criar(conn, pessoa, dados)


@router.get("/api/tarefas/{tarefa_id}")
def obter_tarefa(tarefa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.obter(conn, pessoa, tarefa_id)


@router.put("/api/tarefas/{tarefa_id}")
def atualizar_tarefa(
    tarefa_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.atualizar(conn, pessoa, tarefa_id, dados)


@router.delete("/api/tarefas/{tarefa_id}")
def remover_tarefa(tarefa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            resultado = tarefas.remover(conn, pessoa, tarefa_id)
    return {"ok": True, "resultado": resultado}


@router.post("/api/tarefas/{tarefa_id}/ordem")
def reordenar_tarefa(
    tarefa_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.reordenar(conn, pessoa, tarefa_id, int(dados.get("sort_order") or 0))


@router.get("/api/tarefas/{tarefa_id}/eventos")
def listar_eventos(
    tarefa_id: str,
    desde: str | None = None,
    limite: int = 50,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            itens = tarefas.listar_eventos(conn, pessoa, tarefa_id, desde, limite)
    return {"itens": itens, "proximo": None}


@router.post("/api/tarefas/{tarefa_id}/eventos", status_code=201)
def comentar(
    tarefa_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.comentar(conn, pessoa, tarefa_id, dados.get("texto"))


@router.post("/api/tarefas/{tarefa_id}/links", status_code=201)
def ligar(tarefa_id: str, dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            return tarefas.ligar(conn, pessoa, tarefa_id, dados.get("kind"), dados.get("ref_id"))


@router.delete("/api/tarefas/{tarefa_id}/links/{link_id}")
def desligar(
    tarefa_id: str, link_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            tarefas.desligar(conn, pessoa, tarefa_id, link_id)
    return {"ok": True}
