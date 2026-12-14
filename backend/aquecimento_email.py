from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from pydantic import SecretStr
from playwright.async_api import Error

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
    : '#mectrl_main_trigger, #O365_MainLink_Me, #mectrl_currentAccount_secondary';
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
  const botao = elementos.find(el => ['mectrl_main_trigger','O365_MainLink_Me'].includes(el.id));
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


ORIGENS_LOGIN_OUTLOOK = {"https://login.live.com", "https://login.microsoftonline.com"}


async def preencher_senha_outlook(pagina, email: str, senha: SecretStr) -> bool:
    url = urlsplit(pagina.url)
    origem = f"{url.scheme}://{url.netloc}"
    if origem not in ORIGENS_LOGIN_OUTLOOK:
        return False
    campo = None
    try:
        campo = await pagina.evaluate_handle("""([origem, email]) => {
          if (window !== top || location.origin !== origem) return null;
          const visivel = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
          const contas = [...document.querySelectorAll('#displayName, #userDisplayName, #usernameDisplay, [data-testid=displayName], [data-testid=usernameDisplay], input[autocomplete=username][readonly]')]
            .filter(visivel).map(el => (el.value || el.textContent).trim().toLowerCase()).filter(Boolean);
          if (!contas.length || !contas.every(conta => conta === email)) return null;
          const campos = [...document.querySelectorAll('input[type=password]')].filter(visivel);
          const el = campos[0];
          if (campos.length !== 1 || el.disabled || el.readOnly || el.value ||
              !(el.name === 'passwd' || el.autocomplete === 'current-password') ||
              el.autocomplete === 'new-password') return null;
          return el;
        }""", [origem, email.lower()])
        elemento = campo.as_element()
        if elemento is None:
            return False
        await elemento.fill(senha.get_secret_value(), timeout=1500)
        return True
    except Error:
        return False
    finally:
        if campo is not None:
            await campo.dispose()


async def entrar(contexto, perfil: EmailDoPerfil, parar: asyncio.Event, *, mostrar: bool = True) -> None:
    for nome, email in perfil.contas:
        if parar.is_set():
            return
        existentes = [p for p in contexto.pages if caixa_aberta(nome, p.url)]
        pagina = None
        for aberta in existentes:
            try:
                origem = "https://" + urlsplit(aberta.url).netloc
                if await aberta.evaluate(IDENTIDADE_DA_CAIXA, [origem, email, False]):
                    pagina = aberta
                    break
            except Error:
                continue
        reutilizar = pagina is not None
        if pagina is None and len(existentes) == 1:
            pagina = existentes[0]
        if pagina is None:
            pagina = await contexto.new_page()
        url = ("https://mail.google.com/mail/?" + urlencode({"authuser": email}) if nome == "Gmail"
               else "https://outlook.live.com/mail/0/?" + urlencode({"login_hint": email}))
        try:
            if mostrar:
                await pagina.bring_to_front()
            if not reutilizar:
                await pagina.goto(url, wait_until="commit", timeout=30000)
            senha_preenchida = False
            prazo = time.monotonic() + 300
            while not parar.is_set() and time.monotonic() < prazo and not pagina.is_closed():
                url_atual = pagina.url
                if nome == "Outlook" and perfil.senha_outlook and not senha_preenchida:
                    senha_preenchida = await preencher_senha_outlook(pagina, email, perfil.senha_outlook)
                if caixa_aberta(nome, url_atual):
                    try:
                        if await pagina.evaluate(IDENTIDADE_DA_CAIXA, ["https://" + urlsplit(url_atual).netloc, email, True]):
                            break
                    except Error:
                        pass
                await asyncio.sleep(0.5)
            else:
                if not parar.is_set():
                    raise LoginInterrompido(f"Login no {nome} não confirmado. Abra a caixa da conta cadastrada e tente novamente.")
        except Error:
            raise LoginInterrompido(f"Não consegui abrir o {nome} deste perfil.") from None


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
