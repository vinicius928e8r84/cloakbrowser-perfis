from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.async_api import Error

from . import shopify_navegador as nav
from . import totp_codigo
from .shopify_dados import DadosConta

DEV = "https://dev.shopify.com/dashboard/"
URL_DO_APP = "https://shopify.dev/apps/default-app-home"
NOME_DO_APP = "app"

ACHAR_APP = r"""() => {
  const normal = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const itens = [...document.querySelectorAll('a, button, [role=link], [role=row], tr')]
    .filter(el => el.getClientRects().length > 0 && normal(el.innerText) === 'app');
  if (!itens.length) return null;
  const el = itens[0];
  el.scrollIntoView({block: 'center'});
  const r = el.getBoundingClientRect();
  return {x: r.left + r.width / 2, y: r.top + r.height / 2};
}"""

MARCAR_ESCOPOS = r"""() => {
  const dialogo = [...document.querySelectorAll('[role=dialog], dialog')]
    .find(el => el.getClientRects().length > 0 && /scope|escopo/i.test(el.innerText || ''));
  const raiz = dialogo || document;
  const caixas = [];
  const juntar = alvo => {
    for (const el of alvo.querySelectorAll('input[type=checkbox]')) {
      if (el.getClientRects().length > 0 && !el.disabled && !el.checked) caixas.push(el);
    }
    for (const el of alvo.querySelectorAll('*')) if (el.shadowRoot) juntar(el.shadowRoot);
  };
  juntar(raiz);
  if (!caixas.length) return 0;
  caixas[0].click();
  return 1;
}"""

EXPANDIR_ESCOPOS = r"""() => {
  const dialogo = [...document.querySelectorAll('[role=dialog], dialog')]
    .find(el => el.getClientRects().length > 0 && /scope|escopo/i.test(el.innerText || ''));
  const raiz = dialogo || document;
  let total = 0;
  const juntar = alvo => {
    for (const el of alvo.querySelectorAll('[aria-expanded="false"]')) {
      if (el.getClientRects().length > 0) { el.click(); total++; }
    }
    for (const el of alvo.querySelectorAll('*')) if (el.shadowRoot) juntar(el.shadowRoot);
  };
  juntar(raiz);
  return total;
}"""

CREDENCIAL = r"""([rotulo]) => {
  const normal = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const alvo = normal(rotulo);
  const todos = [];
  const juntar = raiz => {
    for (const el of raiz.querySelectorAll('*')) if (el.getClientRects().length) todos.push(el);
    for (const el of raiz.querySelectorAll('*')) if (el.shadowRoot) juntar(el.shadowRoot);
  };
  juntar(document);
  for (const el of todos) {
    if (!el.matches || !el.matches('input, textarea')) continue;
    const texto = [el.getAttribute('aria-label'), el.placeholder, el.name, el.id,
      ...Array.from(el.labels || [], label => label.innerText)].map(normal).join(' ');
    if (texto.includes(alvo) && el.value) return el.value;
  }
  for (const el of todos) {
    if (el.children.length || !normal(el.innerText).includes(alvo)) continue;
    let pai = el.parentElement;
    for (let nivel = 0; nivel < 6 && pai; nivel++) {
      const campo = [...pai.querySelectorAll('input, textarea')].find(item => item.value && item.value.length >= 8);
      if (campo) return campo.value;
      const linhas = (pai.innerText || '').split('\n').map(s => s.trim())
        .filter(s => s && !normal(s).includes(alvo));
      for (const linha of linhas) if (/^[A-Za-z0-9_-]{16,}$/.test(linha)) return linha;
      pai = pai.parentElement;
    }
  }
  return null;
}"""


@dataclass(frozen=True, repr=False)
class CredenciaisApp:
    dominio: str
    client_id: str
    client_secret: str


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


async def _nova_pagina(contexto, antes: set[int], prazo: float = 15):
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        for pagina in contexto.pages:
            if id(pagina) not in antes:
                return pagina
        await asyncio.sleep(0.3)
    return None


async def _ir_dev(contexto, pagina, dominio: str):
    handle = dominio.removesuffix(".myshopify.com")
    antes = {id(outra) for outra in contexto.pages}
    await nav.ir(pagina, f"https://admin.shopify.com/store/{handle}/settings/apps")
    await asyncio.sleep(2.5)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    await nav.clicar_texto(pagina, ("develop apps", "desenvolver apps", "develop apps for your store",
                                    "desenvolver apps para sua loja"),
                           alvo="button, a, [role=button]", prazo=4)
    await asyncio.sleep(2)
    nova = await _nova_pagina(contexto, antes, 5)
    if nova:
        pagina = nova
        await asyncio.sleep(2)
    if _host(pagina.url) != "dev.shopify.com":
        await nav.ir(pagina, DEV)
        await asyncio.sleep(2.5)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    if _host(pagina.url) == "accounts.shopify.com":
        raise nav.ErroShopify("A sessão do perfil não entrou no Dev Dashboard da Shopify. Entre na Shopify e tente novamente.",
                              manual=True)
    return pagina


async def _abrir_app(pagina) -> bool:
    fim = time.monotonic() + 15
    while time.monotonic() < fim:
        try:
            posicao = await pagina.evaluate(ACHAR_APP)
        except Error:
            posicao = None
        if posicao:
            await pagina.mouse.click(posicao["x"], posicao["y"])
            await asyncio.sleep(2)
            return True
        await asyncio.sleep(0.5)
    return False


async def _criar_app(pagina) -> None:
    if not await nav.clicar_texto(pagina, ("create app", "create an app", "new app", "criar app", "criar aplicativo"),
                                  alvo="button, a, [role=button]", prazo=15):
        raise nav.ErroShopify("Não encontrei o botão de criar aplicativo no Dev Dashboard.", manual=True)
    await asyncio.sleep(1.5)
    await nav.clicar_texto(pagina, ("start from dev dashboard", "começar pelo dev dashboard", "dev dashboard"),
                           alvo="button, a, [role=button], label, [role=radio], [role=option], li, div", prazo=10)
    await asyncio.sleep(1.5)
    if not await nav.preencher_por_rotulo(pagina, ("app name", "name", "nome do app", "nome do aplicativo"),
                                          NOME_DO_APP, prazo=10):
        raise nav.ErroShopify("Não encontrei o campo do nome do aplicativo.", manual=True)
    await nav.clicar_texto(pagina, ("create", "criar", "create app", "criar aplicativo"),
                           alvo="button, input[type=submit], [role=button]", prazo=5)
    await asyncio.sleep(3)


async def _abrir_versao(pagina) -> bool:
    await nav.esperar_texto(pagina, ("versions", "create version", "install app", "settings", "overview"), 20)
    corpo = await nav.texto(pagina)
    if "app url" in corpo or "application url" in corpo or "allowed redirection" in corpo:
        return True
    await nav.clicar_texto(pagina, ("versions", "versões", "versoes"), alvo="a, button, [role=link], [role=tab]", prazo=4)
    await asyncio.sleep(2)
    await nav.clicar_texto(pagina, ("create version", "create a version", "criar versão", "nova versão"),
                           alvo="button, a, [role=button]", prazo=5)
    await asyncio.sleep(2)
    return await nav.esperar_texto(pagina, ("app url", "application url", "allowed redirection"), 15)


async def _marcar_escopos(pagina) -> None:
    await nav.clicar_texto(pagina, ("select scopes", "selecionar escopos", "choose scopes", "add scopes", "edit scopes"),
                           alvo="button, a, [role=button], label", prazo=10)
    await asyncio.sleep(1.5)
    inicio = time.monotonic()
    fim = inicio + 60
    vistos = 0
    while time.monotonic() < fim:
        await pagina.evaluate(EXPANDIR_ESCOPOS)
        try:
            clicados = await pagina.evaluate(MARCAR_ESCOPOS)
        except Error:
            clicados = 0
        if clicados:
            vistos += clicados
            await asyncio.sleep(0.05)
            continue
        if vistos or time.monotonic() > inicio + 12:
            break
        await asyncio.sleep(0.5)
    if vistos == 0:
        raise nav.ErroShopify("Não encontrei a lista de escopos do aplicativo Shopify.", manual=True)
    await nav.clicar_texto(pagina, ("done", "save", "apply", "add", "concluir", "salvar", "adicionar"),
                           alvo="button, input[type=submit], [role=button]", prazo=5)
    await asyncio.sleep(2)


async def _liberar_versao(pagina) -> None:
    if not await nav.preencher_por_rotulo(
        pagina, ("app url", "application url", "url do app", "url da aplicação"), URL_DO_APP, prazo=15,
    ):
        raise nav.ErroShopify("Não encontrei o campo App URL da versão do aplicativo.", manual=True)
    await _marcar_escopos(pagina)
    await nav.clicar_texto(pagina, ("release", "liberar", "publicar"), alvo="button, input[type=submit], [role=button]", prazo=10)
    await asyncio.sleep(3)


async def _responder_2fa(pagina, dados: DadosConta) -> bool:
    corpo = await nav.texto(pagina)
    if ("authenticator app" in corpo or "aplicativo autenticador" in corpo
            or "app de autenticação" in corpo):
        await nav.clicar_texto(
            pagina, ("authenticator app", "aplicativo autenticador", "app de autenticação", "use authenticator"),
            alvo="button, a, label, [role=button], [role=radio], [role=option]", prazo=0,
        )
        await asyncio.sleep(1)
    if not await nav.esperar_seletor(pagina, ("input[autocomplete=\"one-time-code\"]", "input[name*=\"code\"]",
                                              "input[id*=\"code\"]"), 1):
        return False
    if not dados.totp:
        raise nav.ErroShopify("A Shopify pediu o código 2FA, mas a chave não está no perfil.", manual=True)
    try:
        codigo = totp_codigo.codigo(dados.totp)
    except ValueError:
        raise nav.ErroShopify("A chave 2FA da Shopify no perfil não é válida.", manual=True) from None
    if not await nav.preencher(pagina, ("input[autocomplete=\"one-time-code\"]", "input[name*=\"code\"]",
                                        "input[id*=\"code\"]", "#account_otp"), codigo, prazo=4):
        raise nav.ErroShopify("Não encontrei o campo do código 2FA da Shopify.", manual=True)
    await nav.clicar_texto(pagina, ("verify", "continue", "confirm", "log in", "verificar", "continuar", "confirmar", "entrar"),
                           alvo="button, input[type=submit], [role=button]", prazo=1.5)
    await asyncio.sleep(2)
    return True


async def _instalar(contexto, pagina, dominio: str, dados: DadosConta) -> None:
    antes = {id(outra) for outra in contexto.pages}
    if not await nav.clicar_texto(pagina, ("install app", "install", "instalar app", "instalar"),
                                  alvo="button, a, [role=button]", prazo=15):
        raise nav.ErroShopify("Não encontrei o botão de instalar o aplicativo na Shopify.", manual=True)
    instalacao = await _nova_pagina(contexto, antes, 15)
    alvo = instalacao or pagina
    await asyncio.sleep(2)
    handle = dominio.removesuffix(".myshopify.com")
    fim = time.monotonic() + 90
    while time.monotonic() < fim:
        await nav.conferir_desafio(alvo)
        corpo = await nav.texto(alvo)
        if await _responder_2fa(alvo, dados):
            await asyncio.sleep(2)
            continue
        if any(trecho in corpo for trecho in ("app installed", "aplicativo instalado", "installed", "instalado")) \
                and "install app" not in corpo and "instalar app" not in corpo:
            return
        if any(trecho in corpo for trecho in ("choose a store", "select a store", "escolha uma loja", "selecione uma loja")):
            escolheu = await nav.clicar_texto(alvo, (dominio, handle, dados.nome_loja),
                                              alvo="a, button, [role=option], [role=row], li, label", prazo=1.5)
            if not escolheu and not await nav.clicar_seletor(alvo, "[role=option], input[type=radio]", prazo=3000):
                raise nav.ErroShopify("Não consegui escolher a loja para instalar o aplicativo Shopify.",
                                      manual=True)
            await asyncio.sleep(2)
            continue
        if await nav.clicar_texto(alvo, ("install app", "install", "instalar app", "instalar", "approve", "approve app", "autorizar"),
                                  alvo="button, input[type=submit], [role=button]", prazo=1.5):
            await asyncio.sleep(3)
            continue
        if await nav.clicar_texto(alvo, ("continue", "continuar", "next", "avançar"),
                                  alvo="button, input[type=submit], [role=button]", prazo=0):
            await asyncio.sleep(2)
            continue
        if _host(alvo.url) == "accounts.shopify.com" and "continue with email" in corpo:
            raise nav.ErroShopify("A instalação do aplicativo pediu login novamente. Entre na Shopify no perfil e tente novamente.",
                                  manual=True)
        await asyncio.sleep(1)
    raise nav.ErroShopify("A instalação do aplicativo Shopify não foi confirmada.", manual=True)


async def _credenciais(pagina, dominio: str) -> CredenciaisApp:
    await nav.clicar_texto(pagina, ("settings", "configurações", "configuracoes"),
                           alvo="a, button, [role=link], [role=tab]", prazo=8)
    await asyncio.sleep(2)
    await nav.esperar_texto(pagina, ("client id", "client secret", "credenciais", "credentials"), 20)
    async def ler(rotulo: str):
        try:
            return await pagina.evaluate(CREDENCIAL, [rotulo])
        except Error:
            return None

    def utilizavel(valor) -> bool:
        return isinstance(valor, str) and len(valor) >= 8 and any(letra.isalnum() for letra in valor)

    client_id = await ler("Client ID")
    client_secret = await ler("Client secret")
    if not utilizavel(client_secret) or not utilizavel(client_id):
        await nav.clicar_texto(pagina, ("reveal", "show", "mostrar", "revelar"),
                               alvo="button, [role=button]", prazo=2)
        await asyncio.sleep(1)
        client_id = client_id or await ler("client id")
        client_secret = await ler("Client secret") or client_secret
    if not utilizavel(client_id) or not utilizavel(client_secret):
        raise nav.ErroShopify("Não consegui ler o Client ID e o Client secret do aplicativo Shopify.", manual=True)
    return CredenciaisApp(dominio=dominio, client_id=str(client_id), client_secret=str(client_secret))


async def garantir_app(contexto, pagina, dados: DadosConta, dominio: str) -> CredenciaisApp:
    pagina = await _ir_dev(contexto, pagina, dominio)
    await nav.esperar_texto(pagina, ("create app", "criar app", "apps", "aplicativos"), 20)
    inicio = await nav.texto(pagina)
    if "create app" not in inicio and "criar app" not in inicio:
        await nav.clicar_texto(pagina, ("apps", "aplicativos", "aplicações"),
                               alvo="a, [role=link], button, [role=tab]", prazo=3)
        await asyncio.sleep(1.5)
    if not await _abrir_app(pagina):
        antes = {id(outra) for outra in contexto.pages}
        await _criar_app(pagina)
        nova = await _nova_pagina(contexto, antes, 8)
        if nova:
            pagina = nova
            await asyncio.sleep(2)
    await asyncio.sleep(2)
    await _abrir_versao(pagina)
    await _liberar_versao(pagina)
    if not await nav.esperar_texto(pagina, ("install app", "instalar app"), 5):
        await nav.clicar_texto(pagina, ("apps", "aplicativos"), alvo="a, [role=link], button", prazo=2)
        await asyncio.sleep(1)
        await _abrir_app(pagina)
    await _instalar(contexto, pagina, dominio, dados)
    return await _credenciais(pagina, dominio)
