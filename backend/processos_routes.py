from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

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


@router.get("/cloud-api/v1/perfis/{id}/processos")
def consultar_api(perfil: Perfil):
    return processos_perfil.ler(perfil["id"])


@router.patch("/cloud-api/v1/perfis/{id}/processos")
def atualizar_api(perfil: Editavel, pedido: Atualizacao):
    return _atualizar(perfil["id"], pedido)
