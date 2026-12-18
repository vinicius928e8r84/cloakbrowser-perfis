from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import estilos_de_loja
from . import loja_geracao_routes as geracao
from . import loja_infoprodutos as info
from .informacoes_usuario_routes import carregar, conta_local

router = APIRouter()


class PedidoDeEstilo(BaseModel):
    nome: str


@router.get("/api/estilos-de-loja")
def listar_estilos():
    return {"estilos": [estilo.model_dump(mode="json") for estilo in estilos_de_loja.listar()]}


@router.post("/api/profiles/{profile_id}/store-generation/estilo", status_code=201)
def cadastrar_estilo(profile_id: UUID, pedido: PedidoDeEstilo, request: Request):
    perfil = str(profile_id)
    conta_local(perfil, request)
    raiz = geracao._raiz(perfil)
    estado = geracao._estado(raiz)
    if estado.get("etapa") != "ready":
        raise HTTPException(409, "Gere a loja antes de cadastrar o estilo dela.")
    dados = carregar(perfil, request)
    try:
        loja, _, _, _, referencia = geracao._impressao(dados, raiz)
    except info.ErroLoja as erro:
        raise HTTPException(409, str(erro)) from None
    if referencia != estado.get('revisao', estado.get('referencia')):
        raise HTTPException(409, "Atualize a loja antes de cadastrar o estilo dela.")
    configuracao = dados.store_generation
    try:
        return estilos_de_loja.cadastrar(
            pedido.nome, configuracao.platform, configuracao.category, configuracao.format, loja,
        )
    except estilos_de_loja.NomeDeEstiloRepetido as erro:
        raise HTTPException(409, str(erro)) from None
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from None
