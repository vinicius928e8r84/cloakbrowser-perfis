from __future__ import annotations

import logging
from typing import Literal
from uuid import UUID

from cloakbrowser.license import CloakBrowserLicenseError
from fastapi import APIRouter, HTTPException, Request
from playwright.async_api import Error as ErroDoNavegador
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import catalogo, database
from .browser_instance import browser_mgr
from .browser_manager import ProfileBusyError
from .informacoes_usuario_routes import carregar

router = APIRouter()
logger = logging.getLogger(__name__)
DESTINOS = {
    "login": "https://admin.shopify.com/",
    "cadastro": "https://www.shopify.com/free-trial",
    "gmail": "https://mail.google.com/",
    "outlook": "https://outlook.live.com/mail/",
}

PREENCHER_EMAIL = """email => {
    if (location.origin !== "https://accounts.shopify.com" &&
        location.origin !== "https://www.shopify.com") return;
    const campos = [...document.querySelectorAll('input[type=email]')].filter(
        campo => campo.getClientRects().length && !campo.disabled && !campo.readOnly
    );
    if (campos.length !== 1 || campos[0].value) return;
    const campo = campos[0];
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(campo, email);
    campo.dispatchEvent(new Event('input', {bubbles: true}));
    campo.dispatchEvent(new Event('change', {bubbles: true}));
}"""


class Preparacao(BaseModel):
    destino: Literal["login", "cadastro", "gmail", "outlook"]
    email: Literal["outlook", "gmail"] | None = None


@router.post("/preparar")
async def abrir(profile_id: UUID, escolha: Preparacao, request: Request):
    perfil = str(profile_id)
    dados = await run_in_threadpool(carregar, perfil, request)
    atual = database.get_profile(perfil)
    if not atual or atual.get("archived_at") or catalogo.extras_de([atual])[perfil].get("trava"):
        raise HTTPException(409, "O perfil está arquivado ou em uso por outro Mac.")
    try:
        sessao = browser_mgr.running.get(perfil) or await browser_mgr.launch(atual)
        pagina = await sessao.context.new_page()
        await pagina.goto(DESTINOS[escolha.destino], wait_until="domcontentloaded", timeout=20000)
        await pagina.bring_to_front()
    except ProfileBusyError:
        raise HTTPException(409, "O perfil está ocupado. Tente novamente.") from None
    except CloakBrowserLicenseError:
        raise HTTPException(403, "Confira a licença do navegador e tente novamente.") from None
    except (ErroDoNavegador, OSError, RuntimeError, ValueError):
        raise HTTPException(502, "Não consegui abrir essa página no navegador do perfil.") from None
    if escolha.destino in ("login", "cadastro"):
        login = dados.logins.shopify
        caixa = getattr(dados.logins, escolha.email) if escolha.email else None
        email = (login.email.strip() if login else "") or (caixa.email.strip() if caixa else "")
        if email:
            try:
                await pagina.evaluate(PREENCHER_EMAIL, email)
            except ErroDoNavegador:
                logger.debug("A página mudou antes de preencher o e-mail da Shopify.")
    return {"ok": True}
