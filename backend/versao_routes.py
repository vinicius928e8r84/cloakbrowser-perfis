from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import atualizacao, canais_atualizacao, servidor_routes, versao_combinada
from .servidor_routes import _na_pasta_do_servidor

router = APIRouter()


class Opcao(BaseModel):
    ligado: bool


class PedidoDeCombinar(BaseModel):
    confirmar: bool = False


@router.get("/api/compartilhamento", response_model=Opcao)
async def ler_opcao():
    return {"ligado": versao_combinada.ligado()}


@router.put("/api/compartilhamento", response_model=Opcao,
            dependencies=[Depends(servidor_routes.exigir_gestao_tailscale)])
async def gravar_opcao(pedido: Opcao):
    return {"ligado": versao_combinada.ligar(pedido.ligado)}


@router.get("/api/versao-combinada")
async def conferir_versao():
    return await asyncio.to_thread(versao_combinada.conferir)


@router.post("/api/versao-combinada/combinar")
async def combinar_versao(pedido: PedidoDeCombinar):
    mac = servidor_routes.nome_deste_mac()
    return await _na_pasta_do_servidor(lambda pasta: versao_combinada.combinar(pasta, mac, pedido.confirmar))


@router.post("/api/versao-combinada/baixar-navegador")
async def baixar_navegador_combinado():
    return await _na_pasta_do_servidor(versao_combinada.baixar_combinado)


@router.get("/api/versao-combinada/novidades")
async def ver_novidades():
    return await asyncio.to_thread(versao_combinada.novidades)


class OpcaoDaAtualizacao(BaseModel):
    automatica: bool


@router.get("/api/atualizacao")
async def ver_atualizacao():
    return atualizacao.estado()


@router.put("/api/atualizacao")
async def gravar_atualizacao(pedido: OpcaoDaAtualizacao):
    atualizacao.definir_automatica(pedido.automatica)
    return atualizacao.estado()


@router.post("/api/atualizacao/conferir")
async def conferir_atualizacao():
    return atualizacao.pedir_conferencia()


@router.put("/api/atualizacao/beta")
async def escolher_beta(pedido: Opcao):
    return atualizacao.mudar_beta(pedido.ligado)


@router.post("/api/atualizacao/instalar/{versao}")
async def instalar(versao: str):
    return atualizacao.instalar(versao)


@router.get("/api/atualizacao/vinicius")
def conferir_vinicius():
    try:
        return canais_atualizacao.vinicius()
    except (atualizacao.AtualizacaoRecusada, ValueError, AttributeError) as erro:
        raise HTTPException(502, "Não consegui consultar as novidades do Vinicius.") from erro
