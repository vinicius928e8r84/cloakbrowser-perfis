from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import Error

from . import shopify_email
from . import shopify_navegador as nav
from .shopify_dados import DadosConta
from .shopify_login import CAMPOS_CODIGO, escolher_conta, login, parece_login

ADMIN = "https://admin.shopify.com/"
CADASTRO = "https://accounts.shopify.com/signup?locale=en&signup_strategy=password"

CAMPOS_CADASTRO = (
    (("input[name=\"account[email]\"]", "input#email"), "email"),
    (("input[name=\"account[first_name]\"]", "input#first_name"), "nome"),
    (("input[name=\"account[last_name]\"]", "input#last_name"), "sobrenome"),
    (("input[name=\"account[password]\"]", "input#password"), "senha"),
)
CAMPOS_LOJA = (
    "input[name=\"store_name\"]", "input[name=\"storeName\"]", "input[id=\"store-name\"]",
    "input[placeholder*=\"store name\" i]", "input[placeholder*=\"nome da loja\" i]",
    "input[aria-label*=\"store name\" i]", "input[aria-label*=\"nome da loja\" i]",
)
DOMINIO = re.compile(r"[a-z0-9][a-z0-9-]*\.myshopify\.com")
TEXTO_EXISTE = (
    "already in use", "already exists", "already registered", "already been taken",
    "já está em uso", "já está cadastrado", "já existe",
)
TEXTO_VERIFICACAO = (
    "check your email", "verify your email", "verify your email address", "verify your account",
    "we sent", "enter the code", "enter the 6", "verifique seu e-mail", "confirme seu e-mail",
    "confirme seu email", "código de verificação", "enviamos um código", "email-verification",
)
TEXTO_EMAIL_PENDENTE = (
    "verify your email", "confirm your email", "verifique seu e-mail", "confirme seu e-mail",
    "confirme seu email", "email verification",
)
TEXTO_TELEFONE = (
    "verify your phone", "phone verification", "we sent a code to your phone", "code sent to your phone",
    "verificar seu telefone", "código enviado para o seu telefone",
)


def _conferir_telefone(corpo: str) -> None:
    if any(trecho in corpo for trecho in TEXTO_TELEFONE):
        raise nav.ErroShopify("A Shopify pediu verificação por telefone/SMS. Conclua na janela do perfil e tente novamente.",
                              manual=True)


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def _dominio_da_url(url: str) -> str | None:
    partes = urlsplit(url)
    consulta = parse_qs(partes.query)
    for chave in ("shopPermanentDomain", "shop"):
        for valor in consulta.get(chave, []):
            achado = DOMINIO.search(valor.lower())
            if achado:
                return achado.group(0)
    achado = re.search(r"/store/([a-z0-9][a-z0-9-]*)", partes.path)
    if achado:
        return achado.group(1) + ".myshopify.com"
    if (partes.hostname or "").endswith(".myshopify.com"):
        return (partes.hostname or "").lower()
    return None


def _pagina_admin(contexto):
    for pagina in contexto.pages:
        url = pagina.url
        if _host(url) == "admin.shopify.com" and "/store/" in urlsplit(url).path:
            return pagina
    return None


async def _preencher_cadastro(pagina, dados: DadosConta) -> None:
    valores = {"email": dados.email, "nome": dados.primeiro_nome, "sobrenome": dados.sobrenome,
               "senha": dados.senha}
    for seletores, nome in CAMPOS_CADASTRO:
        if not await nav.preencher(pagina, seletores, valores[nome], prazo=12):
            raise nav.ErroShopify(f"Não encontrei o campo de {nome} no cadastro da Shopify.", manual=True)


async def _cadastrar(contexto, pagina, dados: DadosConta):
    await nav.ir(pagina, CADASTRO)
    await asyncio.sleep(2)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    if not await nav.esperar_seletor(pagina, CAMPOS_CADASTRO[0][0], 30):
        if _host(pagina.url) == "admin.shopify.com":
            return await _finalizar(contexto, pagina, dados, _dominio_da_url(pagina.url), False)
        raise nav.ErroShopify("A tela de cadastro da Shopify não abriu. Tente novamente.", manual=True)
    await _preencher_cadastro(pagina, dados)
    if not await nav.clicar_quando_habilitado(
        pagina, "signup-button button", ("create account", "criar conta", "sign up", "cadastrar"),
    ):
        raise nav.ErroShopify("Não consegui clicar em Create account na Shopify. Confira os campos na janela do perfil.",
                              manual=True)
    await asyncio.sleep(2.5)
    fim = time.monotonic() + 90
    while time.monotonic() < fim:
        await nav.conferir_desafio(pagina)
        endereco = pagina.url
        host = _host(endereco)
        corpo = await nav.texto(pagina)
        _conferir_telefone(corpo)
        if host == "admin.shopify.com":
            return await _finalizar(contexto, pagina, dados, _dominio_da_url(endereco), False)
        if host == "accounts.shopify.com":
            if await escolher_conta(pagina, dados):
                await asyncio.sleep(2)
                continue
            if any(trecho in corpo for trecho in TEXTO_VERIFICACAO):
                return await _apos_verificacao(contexto, pagina, dados, await _verificar_email(contexto, pagina, dados))
            if await parece_login(pagina, corpo):
                return await _apos_login(contexto, pagina, dados, await login(contexto, pagina, dados))
            if any(trecho in corpo for trecho in TEXTO_EXISTE):
                return await _apos_login(contexto, pagina, dados, await login(contexto, pagina, dados))
        await asyncio.sleep(1)
    raise nav.ErroShopify("O cadastro na Shopify não avançou depois do envio. Confira a janela do perfil e tente novamente.",
                          manual=True)


async def _usar_codigo_email(pagina, codigo: str | None) -> bool:
    if not codigo or not await nav.esperar_seletor(pagina, CAMPOS_CODIGO, 2):
        return False
    if not await nav.preencher(pagina, CAMPOS_CODIGO, codigo, prazo=3) and not await nav.digitar(
        pagina, CAMPOS_CODIGO[0], codigo, prazo=3,
    ):
        return False
    await nav.clicar_texto(pagina, ("verify", "confirm", "continue", "next", "verificar", "confirmar", "continuar", "avançar"),
                           alvo="button, input[type=submit], [role=button]", prazo=1.5)
    return True


async def _verificar_email(contexto, pagina, dados: DadosConta):
    confirmacao = await shopify_email.esperar_confirmacao(contexto)
    link_expirado = False
    if confirmacao.link:
        verificacao = await contexto.new_page()
        await nav.ir(verificacao, confirmacao.link)
        await asyncio.sleep(2)
        await nav.dispensar_cookies(verificacao)
        await nav.conferir_desafio(verificacao)
        await nav.clicar_texto(
            verificacao, ("confirm email", "verify email", "confirm", "verify", "continue", "confirmar", "verificar", "continuar"),
            alvo="button, input[type=submit], [role=button]", prazo=2,
        )
        await escolher_conta(verificacao, dados)
        await _usar_codigo_email(verificacao, confirmacao.codigo)
        await asyncio.sleep(2)
        if _host(verificacao.url) == "admin.shopify.com":
            return verificacao
        corpo = await nav.texto(verificacao)
        if any(trecho in corpo for trecho in ("expired", "invalid", "expirado", "inválido")):
            link_expirado = True
            await verificacao.close()
        else:
            return verificacao
    if await _usar_codigo_email(pagina, confirmacao.codigo):
        await asyncio.sleep(2)
        return pagina
    if confirmacao.link:
        if link_expirado:
            raise nav.ErroShopify("O link de verificação da Shopify expirou. Tente novamente para receber outro.",
                                  manual=True)
        return pagina
    raise nav.ErroShopify("O e-mail da Shopify não trouxe um link ou código de verificação utilizável.", manual=True)


async def _apos_verificacao(contexto, pagina, dados: DadosConta, pagina_verificada):
    if _host(pagina_verificada.url) != "admin.shopify.com":
        await nav.ir(pagina_verificada, ADMIN)
        await asyncio.sleep(2.5)
        await nav.dispensar_cookies(pagina_verificada)
        await nav.conferir_desafio(pagina_verificada)
    return await _finalizar(contexto, pagina_verificada, dados, _dominio_da_url(pagina_verificada.url), False)


async def _apos_login(contexto, pagina, dados: DadosConta, pagina_logada):
    if _host(pagina_logada.url) != "admin.shopify.com":
        await nav.ir(pagina_logada, ADMIN)
        await asyncio.sleep(2)
    return await _finalizar(contexto, pagina_logada, dados, _dominio_da_url(pagina_logada.url), False)


async def _finalizar(contexto, pagina, dados: DadosConta, dominio: str | None, ja_verificou: bool):
    pagina, dominio = await _esperar_loja(contexto, pagina, dados, dominio, 180)
    await asyncio.sleep(1.5)
    if not ja_verificou:
        corpo = await nav.texto(pagina)
        if any(trecho in corpo for trecho in TEXTO_EMAIL_PENDENTE):
            pagina_verificada = await _verificar_email(contexto, pagina, dados)
            if _host(pagina_verificada.url) != "admin.shopify.com":
                await nav.ir(pagina_verificada, ADMIN)
                await asyncio.sleep(2)
            pagina = pagina_verificada
            pagina, dominio = await _esperar_loja(contexto, pagina, dados, dominio, 120)
            corpo = await nav.texto(pagina)
            if any(trecho in corpo for trecho in TEXTO_EMAIL_PENDENTE):
                raise nav.ErroShopify("A Shopify ainda pede verificação do e-mail. Confira a caixa do Outlook e tente novamente.",
                                      manual=True)
    return pagina, dominio


async def _esperar_loja(contexto, pagina, dados: DadosConta, dominio: str | None, prazo: float):
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        await nav.conferir_desafio(pagina)
        endereco = pagina.url
        dominio = _dominio_da_url(endereco) or dominio
        host = _host(endereco)
        corpo = await nav.texto(pagina)
        _conferir_telefone(corpo)
        if host == "admin.shopify.com":
            if await _tem_cartao(pagina):
                raise nav.ErroShopify("A Shopify pediu dados de pagamento. Escolha o plano manualmente e tente novamente.",
                                      manual=True)
            caminho = urlsplit(endereco).path
            if dominio and caminho.startswith("/store/"):
                return pagina, dominio
            if await escolher_conta(pagina, dados):
                await asyncio.sleep(2)
                continue
            if await _preencher_loja(pagina, dados, corpo):
                await asyncio.sleep(2)
                continue
            if not dominio and await nav.clicar_texto(
                pagina,
                ("create your first online store", "crie sua primeira loja", "create online store", "criar loja online"),
                alvo="button, a, [role=button]",
                prazo=0,
            ):
                await asyncio.sleep(2)
                continue
            if "/subscribe/store-details" in caminho and await nav.clicar_texto(
                pagina, ("continue", "continuar"), alvo="button, input[type=submit], [role=button]", prazo=1.5,
            ):
                await asyncio.sleep(2)
                continue
            if await nav.clicar_texto(pagina, ("skip", "pular", "decide later", "maybe later", "depois"),
                                      alvo="button, a, [role=button]", prazo=0):
                await asyncio.sleep(2)
                continue
            if not dominio:
                link = await _link_da_loja(pagina)
                if link:
                    await nav.ir(pagina, link)
                    await asyncio.sleep(2)
                    continue
        elif host == "accounts.shopify.com":
            if await escolher_conta(pagina, dados):
                await asyncio.sleep(2)
                continue
            if await parece_login(pagina, corpo):
                pagina = await login(contexto, pagina, dados)
                await asyncio.sleep(2)
                continue
        await asyncio.sleep(1.2)
    raise nav.ErroShopify("Não consegui encontrar a loja Shopify depois do cadastro. Confira a janela do perfil e tente novamente.",
                          manual=True)


async def _preencher_loja(pagina, dados: DadosConta, corpo: str) -> bool:
    if not any(trecho in corpo for trecho in ("store name", "nome da loja", "create your first online store",
                                              "crie sua primeira loja", "name your store", "nomeie sua loja")):
        return False
    preencheu = await nav.preencher_por_rotulo(
        pagina, ("store name", "nome da loja", "name your store"), dados.nome_loja, prazo=1.5,
    ) or await nav.preencher(pagina, CAMPOS_LOJA, dados.nome_loja, prazo=2)
    if preencheu:
        await nav.clicar_texto(pagina, ("continue", "create store", "create", "next", "continuar", "criar loja", "avançar"),
                               alvo="button, input[type=submit], [role=button]", prazo=2)
        return True
    return False


async def _tem_cartao(pagina) -> bool:
    for seletor in ("input[autocomplete=\"cc-number\"]", "input[name*=\"credit_card\"]", "input[name*=\"card\"]"):
        try:
            campo = pagina.locator(seletor).first
            if await campo.count() and await campo.is_visible():
                return True
        except Error:
            continue
    return False


async def _link_da_loja(pagina) -> str | None:
    try:
        return await pagina.evaluate("""() => {
          const a = [...document.querySelectorAll('a[href*="/store/"]')]
            .find(el => el.getClientRects().length > 0 && el.href);
          return a ? a.href : null;
        }""")
    except Error:
        return None


async def abrir_shopify(contexto, dados: DadosConta):
    pagina = _pagina_admin(contexto) or await contexto.new_page()
    await nav.ir(pagina, ADMIN)
    await asyncio.sleep(2.5)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    await nav.esperar(
        pagina,
        "['admin.shopify.com','accounts.shopify.com'].includes(location.hostname)",
        25,
    )
    dominio = _dominio_da_url(pagina.url)
    host = _host(pagina.url)
    if host == "admin.shopify.com" and dominio and urlsplit(pagina.url).path.startswith("/store/"):
        return await _finalizar(contexto, pagina, dados, dominio, False)
    if host == "admin.shopify.com":
        return await _finalizar(contexto, pagina, dados, dominio, False)
    return await _cadastrar(contexto, pagina, dados)
