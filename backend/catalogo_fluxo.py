from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from threading import Event

from fastapi import HTTPException

from . import catalogo, servidor_routes, pasta_pessoal
from . import database as db
from .browser_instance import browser_mgr
from .servidor_transporte import ErroDeTransporte

NAO_CRIADO = (
    "Não consegui falar com o servidor, então o perfil não foi criado. "
    "Confira se a rede privada está ligada e tente de novo."
)
SEM_CONFERENCIA = "Não consegui conferir os perfis no servidor agora."


parar_consultas_do_painel = Event()


def _conferir_agora(parar: Event | None) -> None:
    catalogo.conferir(servidor_routes.criar_pasta_servidor(), browser_mgr.emprestimo.pendente, parar)


async def conferir(mensagem_de_falha: str = SEM_CONFERENCIA, *, parar: Event | None = None) -> None:
    try:
        await asyncio.to_thread(_conferir_agora, parar)
    except HTTPException:
        raise
    except ErroDeTransporte as erro:
        raise HTTPException(502, mensagem_de_falha) from erro
    except Exception as erro:
        raise servidor_routes._traduzir(erro) from erro


async def antes_de_criar() -> None:
    if browser_mgr.emprestimo.ligado():
        await conferir(NAO_CRIADO)


@asynccontextmanager
async def criando(dados: dict):
    em = browser_mgr.emprestimo
    if not em.ligado() or dados.get("titular_pessoal"):
        yield
        return
    perfil_id = db.new_profile_id()
    dados["profile_id"] = perfil_id
    try:
        await em.pegar_e_baixar({"id": perfil_id})
    except HTTPException as erro:
        if erro.status_code == 502:
            raise HTTPException(502, NAO_CRIADO) from erro
        raise
    try:
        yield
    except BaseException:
        await em.desistir(perfil_id)
        raise
    await em.enviar_e_soltar(perfil_id, propagar=True)


@asynccontextmanager
async def com_trava(perfil_id: str, *, enviar: bool = True):
    em = browser_mgr.emprestimo
    if not em.ligado() or browser_mgr.is_active(perfil_id):
        yield
        return
    await em.pegar_e_baixar(db.get_profile(perfil_id))
    try:
        yield
    except BaseException:
        await em.desistir(perfil_id)
        raise
    if enviar:
        await em.enviar_e_soltar(perfil_id, propagar=True)
    else:
        await em.publicar_e_soltar(perfil_id)


@asynccontextmanager
async def duplicando(origem_id: str, copia_id: str):
    em = browser_mgr.emprestimo
    if not em.ligado() or pasta_pessoal.privado(origem_id):
        yield
        return
    segura_origem = not browser_mgr.is_active(origem_id)
    if segura_origem:
        await em.pegar_e_baixar(db.get_profile(origem_id))
    try:
        await em.pegar_e_baixar({"id": copia_id})
    except BaseException:
        if segura_origem:
            await em.desistir(origem_id)
        raise
    try:
        yield
    except BaseException:
        await em.desistir(copia_id)
        if segura_origem:
            await em.desistir(origem_id)
        raise
    try:
        await em.enviar_e_soltar(copia_id, propagar=True)
    finally:
        if segura_origem:
            await em.desistir(origem_id)
