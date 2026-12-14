from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from playwright.async_api import Error
from pydantic import SecretStr

from .informacoes_usuario_routes import InformacoesUsuario


class LoginInterrompido(Exception):
    pass


@dataclass(frozen=True, repr=False)
class EmailDoPerfil:
    contato: str
    contas: tuple[tuple[str, str], ...]

    senha_outlook: SecretStr | None = None

    @classmethod
    def do_cadastro(cls, dados: InformacoesUsuario) -> EmailDoPerfil:
        contas = tuple((nome, login.email.strip()) for nome, login in
                       (("Gmail", dados.logins.gmail), ("Outlook", dados.logins.outlook))
                       if login and login.email.strip())
        outlook = dados.logins.outlook
        senha = SecretStr(outlook.password) if outlook and outlook.email.strip() and outlook.password else None
        return cls((outlook.email.strip() if outlook else "") or next((email for _, email in contas), ""), contas, senha)


def caixa_aberta(nome: str, url: str) -> bool:
    partes = urlsplit(url)
    if partes.scheme != "https":
        return False
    if nome == "Gmail":
        return partes.netloc == "mail.google.com" and partes.path.startswith("/mail/u/")
    return partes.netloc in {"outlook.live.com", "outlook.office.com", "outlook.office365.com", "outlook.cloud.microsoft"} and (
        partes.path == "/mail" or partes.path.startswith("/mail/")
    )


IDENTIDADE_DA_CAIXA = r"""([origem, email, consultarMenu]) => {
  if (location.origin !== origem || !document.body) return false;
  const gmail = location.hostname === 'mail.google.com';
  const seletor = gmail
    ? 'a[href*="/SignOutOptions"], [data-ogsr-up] a[aria-label*="@"]'
    : '#mectrl_main_trigger, #O365_MainLink_Me, #mectrl_currentAccount_secondary, #owa-me-control-container button, button[id*="mectrl"]';
  const visivel = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
  const elementos = [...document.querySelectorAll(seletor)].filter(visivel);
  const enderecos = new Set();
  for (const el of elementos) {
    for (const texto of [el.getAttribute('aria-label'), el.title,
                         el.id === 'mectrl_currentAccount_secondary' ? el.textContent : '']) {
      for (const parte of (texto || '').toLowerCase().split(/[\s()<>,;:"\u200e\u200f]+/)) {
        if (parte.includes('@')) enderecos.add(parte);
      }
    }
  }
  if (!gmail && !enderecos.size) {
    const linhas = [...document.querySelectorAll('[role="treeitem"][aria-level="1"][aria-expanded][data-folder-name][title]')].filter(visivel);
    const caixas = linhas.map(el => el.title.trim().toLowerCase())
      .filter(titulo => /^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(titulo));
    if (caixas.length === 1 && caixas[0] === email.toLowerCase()) return true;
  }
  const botao = elementos.find(el => ['mectrl_main_trigger','O365_MainLink_Me'].includes(el.id))
    || elementos.find(el => el.closest('#owa-me-control-container'))
    || elementos.find(el => (el.id || '').includes('mectrl'));
  if (enderecos.size) {
    const reconhecida = enderecos.size === 1 && enderecos.has(email.toLowerCase());
    if (reconhecida && botao?.dataset.clocapAbriu === 'sim' &&
        (botao.getAttribute('aria-expanded') === 'true' ||
         elementos.some(el => el.id === 'mectrl_currentAccount_secondary'))) {
      delete botao.dataset.clocapAbriu;
      botao.click();
    }
    return reconhecida;
  }
  if (consultarMenu && botao && !botao.dataset.clocapAbriu &&
      botao.getAttribute('aria-expanded') !== 'true' && !document.querySelector('#mectrl_currentAccount_secondary')?.getClientRects().length) {
    botao.dataset.clocapAbriu = 'sim';
    botao.click();
  }
  return false;
}"""


ORIGENS_LOGIN_OUTLOOK = {"login.live.com", "login.microsoftonline.com", "login.microsoft.com",
                         "account.microsoft.com", "account.live.com", "privacynotice.account.microsoft.com"}

TITULO_DA_CAIXA = re.compile(r"^(?:mail|correio)\b", re.IGNORECASE)

TELA_LOGIN = r"""([email]) => {
  const visivel = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const texto = (document.body && document.body.innerText || '').toLowerCase();
  const tem = (...frases) => frases.some(frase => texto.includes(frase));
  const usuario = [...document.querySelectorAll('#usernameEntry, input[autocomplete*="username"]')]
    .find(el => visivel(el) && !el.disabled && !el.readOnly);
  const senha = [...document.querySelectorAll('#passwordEntry, input[type="password"]')]
    .find(el => visivel(el) && !el.disabled && !el.readOnly);
  const botoes = [...document.querySelectorAll('button, input[type=submit], a[role=button], [role=button]')]
    .filter(visivel)
    .map(el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase());
  const marcas = [];
  const dados = window.ServerData || {};
  for (const chave of ['sSignInUsername', 'sPOST_Username', 'sPrefillUsername', 'sSigninName']) {
    const valor = dados[chave];
    if (typeof valor === 'string' && valor.includes('@')) marcas.push(valor.trim().toLowerCase());
  }
  for (const el of document.querySelectorAll('#identityBadge, [data-testid=identityBanner], #displayName, #userDisplayName, #usernameDisplay, input[autocomplete=username][readonly]')) {
    const valor = (el.value || el.getAttribute('aria-label') || el.textContent || '').toLowerCase();
    for (const parte of valor.split(/[\s()<>,;:"\u200e\u200f]+/)) if (parte.includes('@')) marcas.push(parte);
  }
  const alvo = String(email).trim().toLowerCase();
  const conta = !marcas.length ? 'desconhecida' : marcas.every(marca => marca === alvo) ? 'confere' : 'outra';
  return {
    usuario: !!usuario, senha: !!senha, botoes, conta,
    captcha: tem('prove you are human', "let's prove you", 'verify you are human', 'unusual activity',
      'confirm you are human') || !!document.querySelector('iframe[src*="hcaptcha"],iframe[src*="recaptcha"],iframe[src*="arkoselabs"],#cf-challenge-running'),
    verificacao: tem('verify your identity', 'enter the code', 'we need to verify', "we've detected unusual activity",
      'account has been locked', 'help us protect your account', 'enter the security code'),
    bloqueado: tem('too many times', 'too many attempts', 'tentativas demais'),
    senha_errada: tem('password is incorrect', 'incorrect password', 'that password is incorrect',
      'senha está incorreta', 'senha incorreta'),
    termos: tem('updating our terms', 'atualizando nossos termos'),
    kmsi: tem('stay signed in', 'manter conectado', 'manter-se conectado'),
    passkey: tem('passkey', 'chave de acesso'),
    recuperacao: tem('protect your account', 'proteger sua conta', 'recovery', 'not now'),
  };
}"""

CLICAR_POR_ROTULO = r"""(rotulos) => {
  const botoes = [...document.querySelectorAll('button, a[role=button], [role=button], input[type=submit]')]
    .filter(el => el.getClientRects().length && !el.disabled && getComputedStyle(el).visibility !== 'hidden');
  for (const rotulo of rotulos) {
    const alvo = rotulo.toLowerCase();
    for (const el of botoes) {
      const texto = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase();
      if (texto === alvo || texto.includes(alvo)) {
        el.click();
        return true;
      }
    }
  }
  return false;
}"""

CAMPOS_USUARIO = ("#usernameEntry", 'input[autocomplete*="username"]', 'input[type="email"]')
CAMPOS_SENHA = ("#passwordEntry", 'input[type="password"]')
ROTULOS_DOS_INTERSTICIAIS = {
    "kmsi": ("yes", "sim"), "termos": ("next", "avançar", "accept", "aceitar"),
    "passkey": ("cancel", "cancelar", "skip for now"), "recuperacao": ("not now", "agora não", "skip"),
}
PRAZO_DO_LOGIN = 300
ERROS_DO_LOGIN = {
    "bloqueado": "Muitas tentativas de login. Aguarde e tente de novo.",
    "senha_errada": "Senha do Outlook incorreta. Confira no perfil.",
    "captcha": "A Microsoft pediu captcha. Resolva na janela e tente de novo.",
    "verificacao": "A Microsoft pediu verificação da conta. Conclua na janela e tente de novo.",
    "conta_errada": "A página de senha é de outra conta. Confira o e-mail do perfil.",
    "falha": "Login no Outlook não confirmado. Abra a caixa da conta e tente novamente.",
}


@dataclass
class _Tentativas:
    envios_email: int = 0
    envios_senha: int = 0
    intersticiais: int = 0
    idas_ao_mail: int = 0


def _relogio() -> float:
    return time.monotonic()


async def _pausa(segundos: float) -> None:
    await asyncio.sleep(segundos)


def _tem_rotulo(tela: dict, rotulos: tuple[str, ...]) -> bool:
    return any(rotulo in botao for rotulo in rotulos for botao in tela.get("botoes", []))


def _host_de_login(url: str) -> bool:
    return (urlsplit(url).hostname or "").lower() in ORIGENS_LOGIN_OUTLOOK


def _proximo_passo(tela: dict, tentativas: _Tentativas) -> str:
    if tela.get("caixa") and (tela.get("titulo_mail") or tela.get("identidade")):
        return "pronto"
    if tela.get("bloqueado"):
        return "bloqueado"
    if tela.get("senha_errada"):
        return "senha_errada"
    if tela.get("captcha"):
        return "captcha"
    if tela.get("verificacao"):
        return "verificacao"
    url = tela.get("url", "")
    if "complete-client-signin-oauth-silent" in url:
        return "ir_mail" if tentativas.idas_ao_mail < 3 else "falha"
    if "privacynotice.account.microsoft.com" in url:
        return "privacidade" if tentativas.envios_senha == 0 else "ir_mail"
    if "account.microsoft.com" in url:
        return "ir_mail"
    if tela.get("usuario"):
        return "usuario" if tentativas.envios_email < 2 else "falha"
    if tela.get("senha"):
        if tela.get("conta") == "outra":
            return "conta_errada"
        return "senha" if tentativas.envios_senha < 2 else "falha"
    for nome in ("kmsi", "termos", "passkey", "recuperacao"):
        if tela.get(nome) and _tem_rotulo(tela, ROTULOS_DOS_INTERSTICIAIS[nome]):
            return nome
    if tentativas.intersticiais > 8:
        return "falha"
    if not _host_de_login(url) and tentativas.envios_email == 0:
        return "ir_login"
    return "esperar"


async def _ler_tela(pagina, email: str) -> dict:
    url = pagina.url
    host = (urlsplit(url).hostname or "").lower()
    try:
        titulo = await pagina.title()
    except Error:
        titulo = ""
    caixa = caixa_aberta("Outlook", url)
    titulo_mail = bool(TITULO_DA_CAIXA.match(titulo.strip()))
    identidade = False
    if caixa and not titulo_mail:
        try:
            identidade = bool(await pagina.evaluate(
                IDENTIDADE_DA_CAIXA, ["https://" + urlsplit(url).netloc, email, True]))
        except Error:
            pass
    flags: dict = {}
    if host in ORIGENS_LOGIN_OUTLOOK:
        try:
            flags = await pagina.evaluate(TELA_LOGIN, [email]) or {}
        except Error:
            flags = {}
    return {
        "url": url, "caixa": caixa, "titulo_mail": titulo_mail, "identidade": identidade,
        **{chave: bool(flags.get(chave)) for chave in
           ("usuario", "senha", "captcha", "verificacao", "bloqueado", "senha_errada",
            "termos", "kmsi", "passkey", "recuperacao")},
        "botoes": list(flags.get("botoes") or []), "conta": flags.get("conta") or "desconhecida",
    }


async def _caixa_do_outlook(pagina, email: str) -> bool:
    url = pagina.url
    if not caixa_aberta("Outlook", url):
        return False
    try:
        titulo = await pagina.title()
    except Error:
        titulo = ""
    if TITULO_DA_CAIXA.match(titulo.strip()):
        return True
    try:
        return bool(await pagina.evaluate(
            IDENTIDADE_DA_CAIXA, ["https://" + urlsplit(url).netloc, email, True]))
    except Error:
        return False


async def _ir(pagina, url: str) -> None:
    try:
        await pagina.goto(url, wait_until="commit", timeout=30000)
    except Error:
        pass


async def _clicar(pagina, rotulos: tuple[str, ...]) -> bool:
    try:
        return bool(await pagina.evaluate(CLICAR_POR_ROTULO, list(rotulos)))
    except Error:
        return False


async def _preencher_campo(pagina, seletores: tuple[str, ...], valor: str) -> bool:
    for seletor in seletores:
        campo = pagina.locator(f"{seletor}:visible")
        try:
            if await campo.count():
                await campo.first.fill(valor, timeout=2000)
                return True
        except Error:
            continue
    return False


async def _enviar(pagina) -> bool:
    for seletor in ("button[type=submit]:visible", "input[type=submit]:visible"):
        botoes = pagina.locator(seletor)
        try:
            if await botoes.count():
                await botoes.first.click(timeout=5000)
                return True
        except Error:
            continue
    return await _clicar(pagina, ("next", "sign in", "entrar", "avançar"))


async def _entrar_outlook(contexto, perfil: EmailDoPerfil, email: str, parar: asyncio.Event, mostrar: bool) -> None:
    if parar.is_set():
        return
    paginas = [pagina for pagina in contexto.pages if caixa_aberta("Outlook", pagina.url)]
    for aberta in paginas:
        if await _caixa_do_outlook(aberta, email):
            return
    if not perfil.senha_outlook:
        raise LoginInterrompido("A senha do Outlook não está cadastrada no perfil.")
    pagina = paginas[0] if len(paginas) == 1 else await contexto.new_page()
    try:
        if mostrar:
            await pagina.bring_to_front()
    except Error:
        pass
    await _ir(pagina, "https://login.live.com/")
    tentativas = _Tentativas()
    prazo = _relogio() + PRAZO_DO_LOGIN
    while not parar.is_set() and _relogio() < prazo and not pagina.is_closed():
        tela = await _ler_tela(pagina, email)
        acao = _proximo_passo(tela, tentativas)
        if acao == "pronto":
            return
        if acao in ERROS_DO_LOGIN:
            raise LoginInterrompido(ERROS_DO_LOGIN[acao])
        if acao == "usuario":
            if await _preencher_campo(pagina, CAMPOS_USUARIO, email) and await _enviar(pagina):
                tentativas.envios_email += 1
                await _pausa(3.0)
            else:
                await _pausa(1.0)
            continue
        if acao == "senha":
            if await _preencher_campo(pagina, CAMPOS_SENHA, perfil.senha_outlook.get_secret_value()) and await _enviar(pagina):
                tentativas.envios_senha += 1
                await _pausa(3.0)
            else:
                await _pausa(1.0)
            continue
        if acao == "privacidade":
            if await _clicar(pagina, ("ok", "continuar", "continue")):
                await _pausa(2.0)
            else:
                await _ir(pagina, "https://login.live.com/")
                await _pausa(2.0)
            continue
        if acao in ROTULOS_DOS_INTERSTICIAIS:
            if await _clicar(pagina, ROTULOS_DOS_INTERSTICIAIS[acao]):
                tentativas.intersticiais += 1
                await _pausa(2.0)
            else:
                await _pausa(1.0)
            continue
        if acao == "ir_mail":
            await _ir(pagina, "https://outlook.live.com/mail/0/")
            tentativas.idas_ao_mail += 1
            await _pausa(2.0)
            continue
        if acao == "ir_login":
            await _ir(pagina, "https://login.live.com/")
            await _pausa(2.0)
            continue
        await _pausa(1.0)
    if not parar.is_set():
        raise LoginInterrompido(ERROS_DO_LOGIN["falha"])


async def _entrar_gmail(contexto, email: str, parar: asyncio.Event, mostrar: bool) -> None:
    existentes = [pagina for pagina in contexto.pages if caixa_aberta("Gmail", pagina.url)]
    for aberta in existentes:
        try:
            if await aberta.evaluate(IDENTIDADE_DA_CAIXA, ["https://mail.google.com", email, False]):
                return
        except Error:
            continue
    pagina = existentes[0] if len(existentes) == 1 else await contexto.new_page()
    url = "https://mail.google.com/mail/?" + urlencode({"authuser": email})
    try:
        if mostrar:
            await pagina.bring_to_front()
        await pagina.goto(url, wait_until="commit", timeout=30000)
        prazo = _relogio() + PRAZO_DO_LOGIN
        while not parar.is_set() and _relogio() < prazo and not pagina.is_closed():
            if caixa_aberta("Gmail", pagina.url):
                try:
                    if await pagina.evaluate(IDENTIDADE_DA_CAIXA, ["https://mail.google.com", email, True]):
                        return
                except Error:
                    pass
            await _pausa(0.5)
        if not parar.is_set():
            raise LoginInterrompido("Login no Gmail não confirmado. Abra a caixa da conta e tente novamente.")
    except Error:
        raise LoginInterrompido("Não consegui abrir o Gmail deste perfil.") from None


async def entrar(contexto, perfil: EmailDoPerfil, parar: asyncio.Event, *, mostrar: bool = True) -> None:
    for nome, email in perfil.contas:
        if parar.is_set():
            return
        if nome == "Outlook":
            await _entrar_outlook(contexto, perfil, email, parar, mostrar)
        else:
            await _entrar_gmail(contexto, email, parar, mostrar)


async def preencher(pagina, contato: str, destino: str) -> None:
    host = (urlsplit(destino).hostname or "").removeprefix("www.")
    if not host or (urlsplit(pagina.url).hostname or "").removeprefix("www.") != host:
        return
    try:
        await pagina.evaluate("""([host, email]) => {
          if (location.protocol !== 'https:' || location.hostname.replace(/^www\\./, '') !== host) return;
          for (const el of document.querySelectorAll('input')) {
            if (!['email', 'text'].includes(el.type) || el.value || el.disabled || el.readOnly ||
                !el.checkVisibility() || !el.getClientRects().length) continue;
            const rotulo = [el.name, el.id, el.placeholder, el.getAttribute('aria-label'),
              ...Array.from(el.labels || [], label => label.textContent)].join(' ');
            const campoEmail = el.type === 'email' || el.autocomplete.split(' ').includes('email') ||
              /e[- ]?mail|correio eletr[oô]nico/i.test(rotulo);
            const form = el.form;
            const descricao = form && [form.id, form.name, form.getAttribute('aria-label'),
              form.querySelector('legend,h1,h2,h3')?.textContent,
              form.querySelector('button[type=submit],button:not([type]),input[type=submit]')?.textContent,
              form.querySelector('input[type=submit]')?.value].join(' ');
            const login = form && (form.querySelector('input[type=password]') ||
              /log[- ]?in|sign[- ]?in|entrar/i.test(descricao));
            const newsletter = form && /newsletter|subscribe|assinar|boletim/i.test(descricao);
            const camposTexto = newsletter && Array.from(form.elements).filter(c =>
              c instanceof HTMLInputElement && c.type === 'text' && c.checkVisibility());
            const campoUnicoSemRotulo = newsletter && camposTexto.length === 1 &&
              !rotulo.trim() && !el.autocomplete;
            if (!campoEmail && !(login && el.autocomplete.split(' ').includes('username')) &&
                !campoUnicoSemRotulo) continue;
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, email);
            el.dispatchEvent(new Event('input', {bubbles:true}));
            el.dispatchEvent(new Event('change', {bubbles:true}));
          }
        }""", [host, contato])
    except Error:
        pass
