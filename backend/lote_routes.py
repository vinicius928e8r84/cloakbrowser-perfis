from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .aquecimento_email import EmailDoPerfil
from . import pastas_acesso
from . import aquecimento_falhas, informacoes_usuario_routes, lote
from .opcoes_lote import OpcoesLote

router = APIRouter()


class SelecaoDePerfis(BaseModel):
    perfis: list[str]


class PedidoDeLote(SelecaoDePerfis):
    opcoes: OpcoesLote | None = None


@router.get("/api/aquecimento/lote")
async def ler_lote():
    return lote.estado()


@router.post("/api/aquecimento/lote/contas")
def contas_cadastradas(pedido: SelecaoDePerfis, request: Request):
    pastas_acesso.conferir_perfis(request, pedido.perfis, "usar")
    encontrados = []
    for pid in dict.fromkeys(pedido.perfis):
        dados = informacoes_usuario_routes.carregar(pid, request)
        if any(login and login.email.strip() for login in (dados.logins.gmail, dados.logins.outlook)):
            encontrados.append(pid)
    return {"perfis": encontrados}


@router.post("/api/aquecimento/lote")
async def aquecer_em_lote(pedido: PedidoDeLote, request: Request):
    pastas_acesso.conferir_perfis(request, pedido.perfis, "usar")
    if pedido.opcoes is None:
        return lote.iniciar(pedido.perfis)
    emails = {}
    if pedido.opcoes.conferir_email or pedido.opcoes.usar_email:
        for pid in dict.fromkeys(pedido.perfis):
            dados = await asyncio.to_thread(informacoes_usuario_routes.carregar, pid, request)
            if pedido.opcoes.usar_email:
                perfil = EmailDoPerfil.do_cadastro(dados)
                if perfil.contas:
                    emails[pid] = perfil
            elif not dados.email.strip():
                raise HTTPException(422, "Preencha o e-mail na aba Usuário de cada perfil selecionado.")
    return lote.iniciar(pedido.perfis, opcoes=pedido.opcoes, emails=emails)


@router.post("/api/aquecimento/lote/parar-depois")
async def parar_o_lote_depois():
    return lote.parar_depois()


@router.post("/api/aquecimento/lote/parar-agora")
async def parar_o_lote_agora():
    return lote.parar_agora()


@router.get("/api/aquecimento/frios")
async def perfis_nao_aquecidos(dias: int = lote.DIAS_SEM_AQUECER):
    return {"dias": dias, "perfis": lote.frios(dias)}


@router.get("/api/aquecimento/falhas")
async def sites_que_falham_muito():
    return {"sites": aquecimento_falhas.com_aviso()}
