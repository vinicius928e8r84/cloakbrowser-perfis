from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import assistente_routes, branding_imagens, chave_da_ia, chaveiro, evomi_routes, loja_geracao_routes, modelos_da_ia, settings_store

router = APIRouter()
router.include_router(assistente_routes.router)
router.include_router(branding_imagens.router)
router.include_router(loja_geracao_routes.router)
router.include_router(evomi_routes.router)


class PedidoDaChave(BaseModel):
    chave: str


@router.get("/api/ia")
async def situacao_da_ia():
    return {"chave_guardada": await asyncio.to_thread(chave_da_ia.definida)}


@router.put("/api/ia/chave")
async def guardar_a_chave(pedido: PedidoDaChave):
    try:
        await asyncio.to_thread(chave_da_ia.guardar, pedido.chave)
    except chave_da_ia.ErroDaChave as erro:
        raise HTTPException(400, str(erro)) from None
    return {"chave_guardada": True}


Provedor = Literal["openai", "evomi", "deepseek"]


@router.get("/api/credenciais/{provedor}")
def situacao_da_credencial(provedor: Provedor):
    try:
        chave = chaveiro.ler_segredo(modelos_da_ia.SERVICO_DAS_APIS, provedor, "a chave de API")
    except chaveiro.SemChaveiro:
        raise HTTPException(503, "Não consegui acessar o Chaves do Mac.") from None
    return {"chave_guardada": chave is not None}


@router.put("/api/credenciais/{provedor}")
def guardar_credencial(provedor: Provedor, pedido: PedidoDaChave):
    chave = pedido.chave.strip()
    if not 1 <= len(chave) <= 1024 or not chave.isascii() or not chave.isprintable() or any(
        caractere.isspace() for caractere in chave
    ):
        raise HTTPException(400, "Cole a chave de API inteira, sem espaços.")
    try:
        chaveiro.gravar_segredo(modelos_da_ia.SERVICO_DAS_APIS, provedor, chave, "a chave de API")
    except chaveiro.SemChaveiro:
        raise HTTPException(503, "Não consegui guardar a chave no Chaves do Mac.") from None
    return {"chave_guardada": True}


class EscolhaDeModelo(BaseModel):
    modelo: str | None


@router.get("/api/modelos")
async def listar_modelos():
    escolhas = modelos_da_ia.escolhas()
    return [
        {
            "id": funcao,
            "nome": nome,
            "selecionado": escolhas[funcao],
            "opcoes": [
                {"id": modelo, "provedor": modelos_da_ia.CATALOGO[modelo][0], "nome": modelos_da_ia.CATALOGO[modelo][1]}
                for modelo in permitidos
            ],
        }
        for funcao, (nome, permitidos) in modelos_da_ia.FUNCOES.items()
    ]


@router.put("/api/modelos/{funcao}")
async def escolher_modelo(funcao: str, pedido: EscolhaDeModelo):
    if funcao not in modelos_da_ia.FUNCOES:
        raise HTTPException(404, "Função desconhecida.")
    if pedido.modelo is not None and pedido.modelo not in modelos_da_ia.FUNCOES[funcao][1]:
        raise HTTPException(400, "Este modelo não está disponível para a função.")
    dados = settings_store.load_settings()
    escolhas = modelos_da_ia.escolhas(dados)
    escolhas[funcao] = pedido.modelo
    dados["modelos_ia"] = escolhas
    settings_store.save_settings(dados)
    return {"selecionado": modelos_da_ia.escolhas(dados)[funcao]}
