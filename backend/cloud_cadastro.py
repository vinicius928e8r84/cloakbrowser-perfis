from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, ValidationError

from . import informacoes_usuario_routes as dados
from .cloud_acoes import Pedido
from .cloud_api import conta_de_acoes
from .cloud_exclusoes import _edicao_dos_campos
from .cloud_perfis import Editavel

router = APIRouter(prefix="/cloud-api/v1/perfis", dependencies=[Depends(conta_de_acoes)])
Texto = Annotated[str, Field(max_length=500)]


class Usuario(Pedido):
    first_name: Texto | None = None
    last_name: Texto | None = None
    company_name: Texto | None = None
    email: Texto | None = None
    city: Texto | None = None
    address_region: Texto | None = None
    address_country: Texto | None = None


class Login(Pedido):
    email: Texto


class Catalogo(Pedido):
    language: Texto | None = None
    currency: Texto | None = None
    market: Texto | None = None
    timezone: Texto | None = None
    niche: Texto | None = None
    brand: Texto | None = None


class Configuracao(Pedido):
    enabled: bool | None = None
    platform: Literal["shopify", "web"] | None = None
    category: Literal["info", "nutra", "fisico"] | None = None
    format: Literal["vitrine", "checkout"] | None = None
    store_info: Catalogo | None = None


class Loja(Pedido):
    configuracao: Configuracao | None = None
    nome_conexao: Texto | None = None
    formato_conexao: Literal["vitrine", "checkout"] | None = None


def gravar_campos(pid, request, pedido, servico=None):
    campos = pedido.model_dump(exclude_none=True)
    if not campos or len(campos) != len(pedido.model_fields_set):
        raise HTTPException(422, "Informe os campos a alterar.")
    with _edicao_dos_campos:
        conta = dados.conta_local(pid, request)
        atual = dados.carregar(pid, request).model_dump(exclude_none=True)
        destino = atual["logins"].setdefault(servico, {}) if servico else atual
        if (configuracao := campos.pop("configuracao", None)) is not None:
            loja = destino.setdefault("store_generation", {})
            if (catalogo := configuracao.pop("store_info", None)) is not None:
                loja.setdefault("store_info", {}).update(catalogo)
            loja.update(configuracao)
        destino.update(campos)
        try:
            novo = dados.InformacoesUsuario.model_validate(atual)
        except ValidationError:
            raise HTTPException(422, "Para criar a configuração, informe enabled, platform, category e format.") from None
        return dados.salvar(conta, novo)


@router.patch("/{id}/usuario")
def editar_usuario(perfil: Editavel, pedido: Usuario, request: Request):
    return gravar_campos(perfil["id"], request, pedido)


@router.patch("/{id}/loja")
def editar_loja(perfil: Editavel, pedido: Loja, request: Request):
    return gravar_campos(perfil["id"], request, pedido)


@router.patch("/{id}/logins/{servico}")
def editar_login(perfil: Editavel, pedido: Login, request: Request,
                 servico: Literal["gmail", "outlook", "shopify", "stripe", "facebook", "instagram", "tiktok"]):
    return gravar_campos(perfil["id"], request, pedido, servico)
