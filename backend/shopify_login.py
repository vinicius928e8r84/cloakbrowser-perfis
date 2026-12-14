from __future__ import annotations

import asyncio
import time
from urllib.parse import urlsplit

from . import shopify_navegador as nav
from . import totp_codigo
from .shopify_dados import DadosConta

LOGIN = "https://accounts.shopify.com/login"
CAMPOS_EMAIL = ("#account_email", "input[name=\"account[email]\"]", "input[type=email]")
CAMPOS_SENHA = ("#account_password", "input[name=\"account[password]\"]", "input[type=password]")
CAMPOS_CODIGO = (
    "#email-verification-code", "#account_otp", "input#otp",
    "input[autocomplete=\"one-time-code\"]", "input[name*=\"otp\"]", "input[name*=\"code\"]",
    "input[id*=\"code\"]", "input[maxlength=\"6\"]",
)
TEXTO_SENHA_ERRADA = (
    "incorrect email or password", "email or password is incorrect", "that password is incorrect",
    "wrong password", "senha ou e-mail incorretos", "e-mail ou senha incorreta", "senha incorreta",
)
TEXTO_SEM_CONTA = ("no account found", "we couldn't find", "não encontramos", "não existe uma conta")


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def parece_login(pagina, corpo: str) -> bool:
    if "continue with email" in corpo or "entrar com e-mail" in corpo or "sign in with passkey" in corpo:
        return True
    return urlsplit(pagina.url).path.startswith(("/lookup", "/login"))


async def escolher_conta(pagina, dados: DadosConta) -> bool:
    corpo = await nav.texto(pagina)
    if "passkey" in corpo or "chave de acesso" in corpo:
        return await nav.clicar_texto(
            pagina,
            ("not now", "use password", "use your password", "try another way", "skip for now",
             "agora não", "usar senha", "outra forma", "pular"),
            alvo="button, a, [role=button]",
            prazo=1.5,
        )
    if "/select" in urlsplit(pagina.url).path or "choose an account" in corpo or "escolha uma conta" in corpo:
        if await nav.clicar_texto(pagina, (dados.email,), alvo="a, button, [role=option], [role=row], li", prazo=0):
            await asyncio.sleep(1.5)
            await nav.clicar_texto(pagina, ("continue", "continuar", "select", "selecionar"),
                                   alvo="button, a, [role=button]", prazo=0)
            return True
        if await nav.clicar_texto(pagina, ("select", "selecionar"), alvo="button, a, [role=button]", prazo=0):
            return True
    return False


async def usar_codigo_totp(pagina, dados: DadosConta) -> bool:
    corpo = await nav.texto(pagina)
    if ("authenticator app" in corpo or "aplicativo autenticador" in corpo
            or "app de autenticação" in corpo):
        await nav.clicar_texto(
            pagina, ("authenticator app", "aplicativo autenticador", "app de autenticação", "use authenticator"),
            alvo="button, a, label, [role=button], [role=radio], [role=option]", prazo=0,
        )
        await asyncio.sleep(1)
    if not await nav.esperar_seletor(pagina, CAMPOS_CODIGO, 1):
        return False
    if not dados.totp:
        raise nav.ErroShopify("A conta Shopify está pedindo o código do autenticador, mas a chave 2FA não está no perfil. "
                              "Cadastre a chave em Logins → Shopify → 2FA.", manual=True)
    try:
        codigo = totp_codigo.codigo(dados.totp)
    except ValueError:
        raise nav.ErroShopify("A chave 2FA da Shopify no perfil não é válida. Confira Logins → Shopify → 2FA.",
                              manual=True) from None
    if not await nav.preencher(pagina, CAMPOS_CODIGO, codigo, prazo=4) and not await nav.digitar(
        pagina, CAMPOS_CODIGO[0], codigo, prazo=4,
    ):
        raise nav.ErroShopify("Não encontrei o campo do código 2FA da Shopify.", manual=True)
    await nav.clicar_texto(pagina, ("verify", "continue", "log in", "sign in", "verificar", "continuar", "entrar"),
                           alvo="button, input[type=submit], [role=button]", prazo=1.5)
    return True


async def login(contexto, pagina, dados: DadosConta):
    if not urlsplit(pagina.url).path.startswith(("/lookup", "/login")):
        await nav.ir(pagina, LOGIN)
        await asyncio.sleep(2)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    if not await nav.esperar_seletor(pagina, CAMPOS_EMAIL, 25):
        if _host(pagina.url) == "admin.shopify.com":
            return pagina
        raise nav.ErroShopify("A tela de login da Shopify não abriu. Tente novamente.", manual=True)
    if not await nav.preencher(pagina, CAMPOS_EMAIL, dados.email, prazo=6):
        raise nav.ErroShopify("Não encontrei o campo de e-mail no login da Shopify.", manual=True)
    if not await nav.preencher(pagina, CAMPOS_SENHA, dados.senha, prazo=6):
        raise nav.ErroShopify("Não encontrei o campo de senha no login da Shopify.", manual=True)
    if not await nav.clicar_quando_habilitado(
        pagina, "button[type=submit]", ("continue with email", "sign in", "log in", "entrar", "continuar com e-mail"),
        prazo=15,
    ):
        raise nav.ErroShopify("Não consegui clicar no botão de entrar da Shopify.", manual=True)
    fim = time.monotonic() + 90
    while time.monotonic() < fim:
        await nav.conferir_desafio(pagina)
        corpo = await nav.texto(pagina)
        if _host(pagina.url) == "admin.shopify.com":
            return pagina
        if any(trecho in corpo for trecho in TEXTO_SENHA_ERRADA):
            raise nav.ErroShopify("A senha da conta Shopify não foi aceita. Confira a senha no perfil.", manual=True)
        if any(trecho in corpo for trecho in TEXTO_SEM_CONTA):
            raise nav.ErroShopify("A Shopify não encontrou uma conta para esse e-mail. Tente o cadastro novamente.",
                                  manual=True)
        if await escolher_conta(pagina, dados):
            await asyncio.sleep(2)
            continue
        if await usar_codigo_totp(pagina, dados):
            await asyncio.sleep(2)
            continue
        await asyncio.sleep(1)
    raise nav.ErroShopify("O login na Shopify não terminou. Confira a janela do perfil e tente novamente.", manual=True)
