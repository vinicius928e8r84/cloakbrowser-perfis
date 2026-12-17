from __future__ import annotations

import asyncio
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import branding_geracao, branding_imagens, chave_da_ia, chaveiro, estilos_de_loja_routes, evomi_routes, loja_geracao_routes, modelos_da_ia, settings_store, venice

router = APIRouter()
router.include_router(branding_geracao.router)
router.include_router(branding_imagens.router)
router.include_router(loja_geracao_routes.router)
router.include_router(estilos_de_loja_routes.router)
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


Provedor = Literal["openai", "evomi", "deepseek", "venice"]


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


def _catalogo_venice() -> dict[str, str]:
    chave = modelos_da_ia.chave_do_provedor("venice")
    if not chave:
        return {}
    try:
        return venice.listar_modelos(chave)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Não consegui consultar os modelos da Venice. Confira a chave em APIs.") from None


def _opcoes(funcao: str, permitidos: tuple, selecionado: str | None, catalogo_venice: dict[str, str]) -> list[dict]:
    opcoes = [
        {"id": modelo, "provedor": modelos_da_ia.CATALOGO[modelo][0], "nome": modelos_da_ia.CATALOGO[modelo][1]}
        for modelo in permitidos
    ]
    if modelos_da_ia.aceita_venice(funcao):
        opcoes.extend({"id": modelo, "provedor": "venice", "nome": nome} for modelo, nome in catalogo_venice.items())
        id_venice = venice.modelo_da_api(selecionado)
        if id_venice and selecionado not in catalogo_venice:
            opcoes.append({"id": selecionado, "provedor": "venice", "nome": id_venice + " (fora do catálogo)"})
    return opcoes


@router.get("/api/modelos")
def listar_modelos():
    escolhas = modelos_da_ia.escolhas()
    aviso = None
    try:
        catalogo_venice = _catalogo_venice()
    except HTTPException as erro:
        catalogo_venice = {}
        aviso = erro.detail
    return [
        {
            "id": funcao,
            "nome": nome,
            "selecionado": escolhas[funcao],
            "opcoes": _opcoes(funcao, permitidos, escolhas[funcao], catalogo_venice),
            **({"aviso": aviso} if aviso and modelos_da_ia.aceita_venice(funcao) else {}),
        }
        for funcao, (nome, permitidos) in modelos_da_ia.FUNCOES.items()
    ]


@router.put("/api/modelos/{funcao}")
async def escolher_modelo(funcao: str, pedido: EscolhaDeModelo):
    if funcao not in modelos_da_ia.FUNCOES:
        raise HTTPException(404, "Função desconhecida.")
    if pedido.modelo is not None and pedido.modelo not in modelos_da_ia.FUNCOES[funcao][1]:
        if not (modelos_da_ia.aceita_venice(funcao) and venice.modelo_da_api(pedido.modelo)
                and pedido.modelo in await asyncio.to_thread(_catalogo_venice)):
            raise HTTPException(400, "Este modelo não está disponível para a função.")
    dados = settings_store.load_settings()
    escolhas = modelos_da_ia.escolhas(dados)
    escolhas[funcao] = pedido.modelo
    dados["modelos_ia"] = escolhas
    settings_store.save_settings(dados)
    return {"selecionado": modelos_da_ia.escolhas(dados)[funcao]}
