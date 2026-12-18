from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import execucoes_agente

from . import acesso_perfis, crm_identidade, database, processos_perfil
from .cloud_perfis import Editavel, Perfil

router = APIRouter()


class Atualizacao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    etapa: str
    estado: Literal["pendente", "aguardando", "em_andamento", "concluido", "erro"]
    origem: Literal["manual", "api", "agente"] = "api"


def _local(perfil, request, editar=False):
    pessoa = crm_identidade.pessoa_atual(request)
    with database.get_db() as conn:
        if not acesso_perfis.pode_ver_perfil(conn, pessoa, perfil) or not database.get_profile(perfil):
            raise HTTPException(404, "Perfil não encontrado.")
        if editar and not acesso_perfis.pode_editar_perfil(conn, pessoa, perfil):
            raise HTTPException(403, "Sem permissão para editar este perfil.")
    return pessoa


def _atualizar(perfil, pedido, autor=None):
    try:
        return processos_perfil.atualizar(perfil, pedido.etapa, pedido.estado, pedido.origem, autor)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro


@router.get("/api/profiles/{profile_id}/processos")
def consultar(profile_id: UUID, request: Request):
    _local(str(profile_id), request)
    return processos_perfil.ler(str(profile_id))


@router.patch("/api/profiles/{profile_id}/processos")
def atualizar(profile_id: UUID, pedido: Atualizacao, request: Request):
    pessoa = _local(str(profile_id), request, editar=True)
    return _atualizar(str(profile_id), pedido, pessoa["id"])


class RegistroExecucao(BaseModel):
    model_config = ConfigDict(extra='forbid')
    versao: int = Field(ge=1)
    etapas: list[str] = Field(min_length=1, max_length=64)
    revisao: int = Field(ge=0)
    etapa: str | None = None
    estado: Literal['em_andamento', 'aguardando', 'nao_confirmado', 'reconferindo', 'confirmado'] | None = None


@router.get('/api/profiles/{profile_id}/execucoes')
def recentes(profile_id: UUID, request: Request):
    _local(str(profile_id), request)
    return execucoes_agente.recentes(profile_id)


@router.get('/api/profiles/{profile_id}/execucoes/{execucao}')
def progresso(profile_id: UUID, execucao: UUID, request: Request):
    _local(str(profile_id), request)
    dados = execucoes_agente.consultar(profile_id, execucao)
    if not dados:
        raise HTTPException(404, 'Execução não encontrada.')
    return dados


@router.put('/api/profiles/{profile_id}/execucoes/{execucao}')
def registrar_progresso(profile_id: UUID, execucao: UUID, pedido: RegistroExecucao, request: Request):
    _local(str(profile_id), request, editar=True)
    try:
        return execucoes_agente.registrar(profile_id, execucao, **pedido.model_dump())
    except ValueError as erro:
        raise HTTPException(409, str(erro)) from erro


@router.get("/cloud-api/v1/perfis/{id}/processos")
def consultar_api(perfil: Perfil):
    return processos_perfil.ler(perfil["id"])


@router.patch("/cloud-api/v1/perfis/{id}/processos")
def atualizar_api(perfil: Editavel, pedido: Atualizacao):
    return _atualizar(perfil["id"], pedido)
