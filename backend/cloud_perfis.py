from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import acesso_perfis, catalogo_fluxo, database, informacoes_usuario_routes, pasta_anexos
from .cloud_api import conta_de_perfis
from .models import ProfileCreate
from .profile_file_routes import list_attachment_folder

router = APIRouter(prefix="/cloud-api/v1/perfis")
Conta = Annotated[dict, Depends(conta_de_perfis)]


class NovoPerfil(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    descricao: str | None = Field(default=None, max_length=20000)


class Descricao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    descricao: str = Field(max_length=20000)


def perfil_visivel(id: str, pessoa: Conta):
    with database.get_db() as conn:
        if not acesso_perfis.pode_ver_perfil(conn, pessoa, id):
            raise HTTPException(404, "Perfil não encontrado.")
    perfil = database.get_profile(id)
    if not perfil or perfil["archived_at"]:
        raise HTTPException(404, "Perfil não encontrado.")
    return perfil


Perfil = Annotated[dict, Depends(perfil_visivel)]


def perfil_editavel(perfil: Perfil, pessoa: Conta):
    with database.get_db() as conn:
        if not acesso_perfis.pode_editar_perfil(conn, pessoa, perfil["id"]):
            raise HTTPException(403, "Sem permissão para editar este perfil.")
    return perfil


Editavel = Annotated[dict, Depends(perfil_editavel)]


def resumo(perfil: dict):
    return {"id": perfil["id"], "name": perfil["name"], "descricao": perfil["notes"],
            "tags": [tag["tag"] for tag in perfil["tags"]], "criado_em": perfil["created_at"]}


@router.post("", status_code=201)
async def criar(pedido: NovoPerfil, pessoa: Conta, request: Request):
    from .profile_routes import criar_para_pessoa

    criado = await criar_para_pessoa(ProfileCreate(name=pedido.name, notes=pedido.descricao), request, pessoa)
    return resumo(criado.model_dump())


@router.get("/{id}")
def consultar(perfil: Perfil):
    return resumo(perfil)


@router.get("/{id}/descricao")
def descricao(perfil: Perfil):
    return {"descricao": perfil["notes"]}


async def salvar_descricao(perfil: dict, valor: str | None):
    async with catalogo_fluxo.com_trava(perfil["id"]):
        atualizado = database.update_profile(perfil["id"], notes=valor)
    if not atualizado:
        raise HTTPException(404, "Perfil não encontrado.")
    return {"descricao": atualizado["notes"]}


@router.put("/{id}/descricao")
async def editar_descricao(perfil: Editavel, pedido: Descricao):
    return await salvar_descricao(perfil, pedido.descricao)


@router.delete("/{id}/descricao", status_code=204)
async def limpar_descricao(perfil: Editavel):
    await salvar_descricao(perfil, None)
    return Response(status_code=204)


@router.get("/{id}/arquivos")
def arquivos(perfil: Perfil):
    return [{k: item[k] for k in ("id", "name", "kind", "size", "state")}
            for item in pasta_anexos.listar_com_pastas_padrao(perfil["id"])]


@router.get("/{id}/arquivos/{pasta}/itens")
def itens_da_pasta(perfil: Perfil, pasta: str, request: Request, path: str = ""):
    return list_attachment_folder(perfil["id"], pasta, request, path)


@router.get("/{id}/contestacao")
def contestacao(perfil: Perfil):
    return {"registros": []}


@router.get("/{id}/{secao}")
def dados_da_secao(secao: Literal["logins", "usuario", "loja"], perfil: Perfil, request: Request):
    info = informacoes_usuario_routes.carregar(perfil["id"], request)
    if secao == "logins":
        return [{"servico": servico, "email": login.email} for servico in type(info.logins).model_fields
                if (login := getattr(info.logins, servico)) is not None and any(login.model_dump(exclude_none=True).values())]
    if secao == "usuario":
        return info.model_dump(include={"first_name", "last_name", "company_name", "email", "city", "address_country", "address_region"})
    loja = info.store_generation
    return {"nome_conexao": info.nome_conexao, "formato_conexao": info.formato_conexao,
            "configuracao": loja.model_dump(include={"enabled", "platform", "category", "format", "store_info"}) if loja else None}
