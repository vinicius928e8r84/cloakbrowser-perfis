from __future__ import annotations

import asyncio
import html
import re
import time
from dataclasses import dataclass

from playwright.async_api import Error

from . import shopify_navegador as nav
from .aquecimento_email import caixa_aberta


@dataclass(frozen=True)
class Confirmacao:
    link: str | None = None
    codigo: str | None = None


ENDERECO_SHOPIFY = re.compile(r"https?://[^\s<>\"']*(?:accounts|admin)\.shopify\.com/[^\s<>\"']+", re.IGNORECASE)
CODIGO_COM_TEXTO = re.compile(r"(?:c[oó]digo|code|pin)[^0-9]{0,40}(\d{6})", re.IGNORECASE)
CODIGO_SOLTO = re.compile(r"\b(\d{6})\b")
ABAS = ("other", "focused", "outros", "prioritários", "focado")

CLICAR_EMAIL = r"""([filtro]) => {
  const visivel = el => {
    if (!el || !el.getClientRects().length) return false;
    const st = getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none';
  };
  const expressao = new RegExp(filtro, 'i');
  const candidatos = [...document.querySelectorAll('[role=group], [role=option], li, div')]
    .filter(el => visivel(el) && expressao.test(el.innerText || ''))
    .sort((a, b) => (a.innerText || '').length - (b.innerText || '').length);
  const linha = candidatos.find(el => {
    const r = el.getBoundingClientRect();
    return r.height > 30 && r.height < 180 && r.width > 200;
  });
  if (!linha) return null;
  linha.scrollIntoView({block: 'center'});
  const r = linha.getBoundingClientRect();
  return {x: r.left + r.width / 2, y: r.top + r.height / 2};
}"""

EXTRAIR_EMAIL = r"""() => {
  const visivel = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const links = [...document.querySelectorAll('a[href]')]
    .filter(visivel)
    .map(a => ({href: a.href, texto: (a.innerText || '').trim()}))
    .filter(link => /shopify/i.test(link.href) || /confirm|verify|confirmar|verificar/i.test(link.texto));
  const texto = (document.body && document.body.innerText) || '';
  return {links, texto};
}"""


def confirmacao_do_email(texto: str, links: list[dict]) -> Confirmacao:
    texto = html.unescape(texto or "")
    candidatos: list[tuple[int, str]] = []
    for link in links:
        endereco = html.unescape(str(link.get("href") or ""))
        rotulo = str(link.get("texto") or "").lower()
        if not ENDERECO_SHOPIFY.match(endereco):
            continue
        if any(parte in endereco.lower() for parte in ("unsubscribe", "help", "privacy", "terms")):
            continue
        if "accounts.shopify.com" not in endereco:
            continue
        proprio = "email-verifications" in endereco.lower() or "verify" in endereco.lower() or "confirm" in endereco.lower()
        prioridade = 0 if proprio or "confirm" in rotulo or "verify" in rotulo or "verificar" in rotulo else 1
        candidatos.append((prioridade, endereco))
    candidatos.sort(key=lambda item: item[0])
    if candidatos:
        return Confirmacao(link=candidatos[0][1], codigo=codigo_do_email(texto))
    achados = [html.unescape(achado).rstrip(".,;)") for achado in ENDERECO_SHOPIFY.findall(texto)]
    achados = [achado for achado in achados
               if not any(parte in achado.lower() for parte in ("unsubscribe", "help", "privacy", "terms"))]
    achados.sort(key=lambda achado: 0 if "email-verifications" in achado.lower() else 1)
    if achados:
        return Confirmacao(link=achados[0], codigo=codigo_do_email(texto))
    return Confirmacao(codigo=codigo_do_email(texto))


def codigo_do_email(texto: str) -> str | None:
    achado = CODIGO_COM_TEXTO.search(texto or "")
    if achado:
        return achado.group(1)
    achado = CODIGO_SOLTO.search(texto or "")
    return achado.group(1) if achado else None


def _pagina_outlook(contexto):
    for pagina in contexto.pages:
        if caixa_aberta("Outlook", pagina.url):
            return pagina
    return None


async def _dispensar_avisos(pagina) -> None:
    corpo = await nav.texto(pagina)
    if any(trecho in corpo for trecho in ("keep access", "recovery method", "método de recuperação", "manter acesso")):
        await nav.clicar_texto(
            pagina,
            ("not now", "agora não", "no thanks", "skip", "pular"),
            alvo="button, a, [role=button]",
            prazo=1.5,
        )


async def _tentar_abrir_email(pagina) -> dict | None:
    for aba in ABAS:
        await nav.clicar_texto(
            pagina,
            (aba,),
            alvo="[role=tab], button",
            prazo=0,
        )
        await asyncio.sleep(1.2)
        try:
            posicao = await pagina.evaluate(
                CLICAR_EMAIL,
                r"shopify|confirm your email|verify your email|verifique seu e-mail|confirme seu e-mail|verification code",
            )
        except Error:
            posicao = None
        if not posicao:
            continue
        try:
            await pagina.mouse.click(posicao["x"], posicao["y"])
            await asyncio.sleep(0.8)
            await pagina.keyboard.press("Enter")
            await asyncio.sleep(2.5)
            dados = await pagina.evaluate(EXTRAIR_EMAIL)
        except Error:
            continue
        if dados and "shopify" in dados["texto"].lower():
            confirmacao = confirmacao_do_email(dados["texto"], dados["links"])
            if confirmacao.link or confirmacao.codigo:
                return {"texto": dados["texto"], "link": confirmacao.link, "codigo": confirmacao.codigo}
    return None


async def esperar_confirmacao(contexto, prazo: float = 180, intervalo: float = 5) -> Confirmacao:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        pagina = _pagina_outlook(contexto)
        if pagina is None:
            await nav.ir(pagina := await contexto.new_page(), "https://outlook.live.com/mail/0/")
        try:
            await pagina.goto("https://outlook.live.com/mail/0/", wait_until="domcontentloaded", timeout=30000)
        except Error:
            await asyncio.sleep(intervalo)
            continue
        if not caixa_aberta("Outlook", pagina.url):
            raise nav.ErroShopify("O Outlook do perfil não está logado. Entre no Outlook e tente novamente.",
                                  manual=True)
        await asyncio.sleep(2)
        await _dispensar_avisos(pagina)
        dados = await _tentar_abrir_email(pagina)
        if dados:
            return Confirmacao(link=dados["link"], codigo=dados["codigo"])
        await asyncio.sleep(intervalo)
    raise nav.ErroShopify("Não encontrei o e-mail de verificação da Shopify no Outlook. "
                          "Confira a caixa de entrada e tente de novo.", manual=True)
