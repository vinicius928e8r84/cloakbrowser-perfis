from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from . import aquecimento_routes, crm_gestao_routes
from .cloud_grupos import ContaGrupos
from .cloud_perfis import Editavel, Perfil

router = APIRouter(prefix="/cloud-api/v1/perfis/{id}")


class Permissao(BaseModel):
    nivel: Literal["ver", "usar"] = "ver"


class Grupo(Permissao):
    grupo: str


@router.get("/compartilhamentos")
def acessos(perfil: Perfil, pessoa: ContaGrupos):
    return crm_gestao_routes.listar_acesso(perfil["id"], pessoa)


@router.put("/compartilhamentos/pessoas/{destinatario}")
def compartilhar(perfil: Perfil, destinatario: str, pedido: Permissao, pessoa: ContaGrupos):
    return crm_gestao_routes.liberar_perfil(perfil["id"], {"pessoa_id": destinatario, "nivel": pedido.nivel}, pessoa)


@router.delete("/compartilhamentos/pessoas/{destinatario}")
def revogar(perfil: Perfil, destinatario: str, pessoa: ContaGrupos):
    return crm_gestao_routes.remover_acesso(perfil["id"], destinatario, pessoa)


@router.put("/compartilhamentos/grupos")
def compartilhar_grupo(perfil: Perfil, pedido: Grupo, pessoa: ContaGrupos):
    return crm_gestao_routes.definir_acesso_grupo(perfil["id"], pedido.model_dump(), pessoa)


@router.delete("/compartilhamentos/grupos/{gid}")
def revogar_grupo(perfil: Perfil, gid: str, pessoa: ContaGrupos):
    return crm_gestao_routes.definir_acesso_grupo(perfil["id"], {"revogar": True, "equipe_id": gid}, pessoa)


@router.get("/aquecimento")
async def aquecimento(perfil: Perfil, pessoa: ContaGrupos):
    return await aquecimento_routes.ler_aquecimento(perfil["id"])


@router.post("/aquecimento/parar")
async def parar(perfil: Editavel, pessoa: ContaGrupos):
    return await aquecimento_routes.parar_aquecimento(perfil["id"])
