from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from uuid import UUID

import httpx
from cloakbrowser.license import CloakBrowserLicenseError
from fastapi import APIRouter, HTTPException, Request
from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool

from . import (
    processos_perfil,
    catalogo,
    chaveiro,
    database,
    shopify_app,
    shopify_conta,
    shopify_dados,
    shopify_navegador,
    shopify_seguranca,
)
from .aquecimento_email import EmailDoPerfil, LoginInterrompido
from .aquecimento_email import entrar as entrar_email
from .browser_instance import browser_mgr
from .browser_manager import ProfileBusyError
from .informacoes_usuario_routes import (
    DESCRICAO,
    SERVICO,
    AppLojaOnline,
    InformacoesUsuario,
    ShopifyApps,
    ShopifyLogin,
    carregar,
    conta_local,
)
from .loja_shopify import LojaShopify

router = APIRouter()
logger = logging.getLogger(__name__)

_ESTADOS: dict[str, dict] = {}
_TAREFAS: dict[str, asyncio.Task] = {}


def _parado() -> dict:
    return {"etapa": "idle", "mensagem": "Nada em andamento.", "erro": None, "manual": False, "dominio": None}


def _mudar(perfil: str, mensagem: str) -> None:
    logger.info("Preparação Shopify %s: %s", perfil, mensagem)
    _ESTADOS[perfil] = {"etapa": "running", "mensagem": mensagem, "erro": None, "manual": False, "dominio": None}


def _falhar(perfil: str, mensagem: str, manual: bool = False) -> None:
    logger.warning("Preparação Shopify %s parou: %s", perfil, mensagem)
    _ESTADOS[perfil] = {
        "etapa": "error", "mensagem": "A preparação automática parou.",
        "erro": mensagem, "manual": manual, "dominio": None,
    }


def _salvar_shopify(conta: str, base: InformacoesUsuario, *, email: str | None = None,
                    senha: str | None = None, two_factor: str | None = None,
                    recovery_codes: str | None = None, app: AppLojaOnline | None = None) -> None:
    bruto = chaveiro.ler_segredo(SERVICO, conta, DESCRICAO)
    atual = InformacoesUsuario.model_validate_json(bruto) if bruto else base
    logins = atual.logins
    shopify = logins.shopify
    if shopify is None:
        shopify = ShopifyLogin()
        logins.shopify = shopify
    if email is not None:
        shopify.email = email
    if senha is not None:
        shopify.password = senha
    if two_factor is not None:
        shopify.two_factor = two_factor
    if recovery_codes is not None:
        shopify.recovery_codes = recovery_codes
    if app is not None:
        apps = shopify.apps or ShopifyApps()
        apps.online_store = app
        shopify.apps = apps
    chaveiro.gravar_segredo(SERVICO, conta, atual.model_dump_json(exclude_none=True), DESCRICAO)


def _validar_app(credenciais: shopify_app.CredenciaisApp, dominio: str) -> AppLojaOnline:
    app = AppLojaOnline(domain=dominio, client_id=credenciais.client_id, client_secret=credenciais.client_secret)
    try:
        with httpx.Client(timeout=20, follow_redirects=False) as cliente:
            loja = LojaShopify(cliente, app)
            dados = loja.consulta("{shop{id myshopifyDomain}}", "shop")
    except Exception as erro:
        raise shopify_navegador.ErroShopify(
            "A Shopify recusou as credenciais do aplicativo. Confira a instalação e os escopos.", manual=True,
        ) from erro
    if not isinstance(dados, dict) or dados.get("myshopifyDomain") != dominio:
        raise shopify_navegador.ErroShopify("A Shopify devolveu uma loja diferente da esperada.", manual=True)
    return AppLojaOnline(domain=dominio, client_id=credenciais.client_id, client_secret=credenciais.client_secret)


async def _rodar(perfil: str, base: InformacoesUsuario, dados: shopify_dados.DadosConta, conta: str) -> None:
    try:
        _mudar(perfil, "Abrindo o perfil")
        atual = database.get_profile(perfil)
        if not atual:
            raise shopify_navegador.ErroShopify("Perfil não encontrado.", manual=True)
        sessao = browser_mgr.running.get(perfil) or await browser_mgr.launch(atual)
        contexto = sessao.context
        outlook = base.logins.outlook
        if not outlook:
            raise shopify_navegador.ErroShopify("Preencha o e-mail e a senha do Outlook no perfil.", manual=True)
        _mudar(perfil, "Entrando no Outlook")
        perfil_email = EmailDoPerfil(
            outlook.email.strip(), (("Outlook", outlook.email.strip()),), SecretStr(outlook.password),
        )
        await entrar_email(contexto, perfil_email, asyncio.Event(), mostrar=True)
        _mudar(perfil, "Verificando a conta Shopify")
        with processos_perfil.acompanhar(perfil, "criar_loja"):
            pagina, dominio = await shopify_conta.abrir_shopify(contexto, dados)
        processos_perfil.atualizar(perfil, "verificar_email")
        await asyncio.to_thread(_salvar_shopify, conta, base, email=dados.email, senha=dados.senha)
        _mudar(perfil, "Ativando o autenticador de dois fatores")
        dados_app = dados

        async def salvar_2fa(segredo: str) -> None:
            nonlocal dados_app
            await asyncio.to_thread(_salvar_shopify, conta, base, two_factor=segredo)
            dados_app = replace(dados_app, totp=segredo)

        with processos_perfil.acompanhar(perfil, "2fa"):
            segredo, codigos = await shopify_seguranca.ativar_2fa(contexto, pagina, dados, dominio, salvar_2fa)
        if segredo and not dados_app.totp:
            dados_app = replace(dados_app, totp=segredo)
        if codigos:
            await asyncio.to_thread(_salvar_shopify, conta, base, recovery_codes=" ".join(codigos))
        _mudar(perfil, "Criando o aplicativo API online")
        credenciais = await shopify_app.garantir_app(contexto, pagina, dados_app, dominio)
        _mudar(perfil, "Validando as credenciais do aplicativo")
        app = await asyncio.to_thread(_validar_app, credenciais, dominio)
        await asyncio.to_thread(_salvar_shopify, conta, base, app=app)
        _ESTADOS[perfil] = {
            "etapa": "ready", "mensagem": "Aplicativo API online pronto e salvo no perfil.",
            "erro": None, "manual": False, "dominio": dominio,
        }
    except shopify_navegador.ErroShopify as erro:
        _falhar(perfil, erro.mensagem, erro.manual)
    except LoginInterrompido as erro:
        _falhar(perfil, str(erro), True)
    except ProfileBusyError:
        _falhar(perfil, "O perfil está ocupado. Feche-o e tente novamente.")
    except CloakBrowserLicenseError:
        _falhar(perfil, "Confira a licença do navegador e tente novamente.")
    except Exception as erro:  # noqa: BLE001
        logger.warning("Preparação automática do Shopify falhou: %s", type(erro).__name__)
        _falhar(perfil, "Não consegui concluir a preparação automática. Confira a janela do perfil e tente novamente.")
    finally:
        _TAREFAS.pop(perfil, None)


@router.get("/conta-shopify")
async def consultar(profile_id: UUID, request: Request):
    perfil = str(profile_id)
    await run_in_threadpool(conta_local, perfil, request)
    return _ESTADOS.get(perfil, _parado())


@router.post("/conta-shopify", status_code=202)
async def iniciar(profile_id: UUID, request: Request):
    perfil = str(profile_id)
    dados = await run_in_threadpool(carregar, perfil, request)
    conta = await run_in_threadpool(conta_local, perfil, request)
    atual = database.get_profile(perfil)
    if not atual or atual.get("archived_at") or catalogo.extras_de([atual])[perfil].get("trava"):
        raise HTTPException(409, "O perfil está arquivado ou em uso por outro Mac.")
    if _ESTADOS.get(perfil, {}).get("etapa") == "running":
        raise HTTPException(409, "A preparação automática deste perfil já está em andamento.")
    try:
        dados_conta = shopify_dados.dados_da_conta(dados, atual.get("name", ""))
    except shopify_navegador.ErroShopify as erro:
        raise HTTPException(422, erro.mensagem) from None
    _mudar(perfil, "Abrindo o perfil")
    tarefa = asyncio.create_task(_rodar(perfil, dados, dados_conta, conta))
    _TAREFAS[perfil] = tarefa
    return _ESTADOS[perfil]
