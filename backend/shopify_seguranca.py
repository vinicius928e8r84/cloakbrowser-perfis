from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import urlsplit

from playwright.async_api import Error

from . import shopify_navegador as nav
from . import totp_codigo
from .shopify_dados import DadosConta

ATIVAR = (
    "turn on two-step", "turn on two-step verification", "turn on two-factor authentication",
    "turn on two-step authentication", "turn on 2fa", "ativar verificação em duas etapas",
    "ativar autenticação em duas etapas", "ativar 2fa",
)
QR = r"""(marcar) => {
  const candidatos = [];
  const juntar = raiz => {
    for (const el of raiz.querySelectorAll('*')) {
      for (const attr of el.attributes || []) {
        if (attr.value && (attr.value.includes('otpauth://') || attr.value.includes('secret='))) {
          candidatos.push(attr.value);
        }
      }
      if (el.shadowRoot) juntar(el.shadowRoot);
    }
  };
  juntar(document);
  const segredoInput = document.querySelector('#app_auth_tfa_secret');
  if (segredoInput && segredoInput.value) candidatos.push(segredoInput.value);
  for (const valor of candidatos) {
    const a = valor.match(/secret=([A-Z2-7]+)/i);
    if (a) return a[1].toUpperCase();
    const b = valor.match(/\b([A-Z2-7]{16,})\b/);
    if (b) return b[1];
  }
  if (marcar) {
    const botoes = [...document.querySelectorAll('button, a, [role=button]')]
      .filter(el => el.getClientRects().length > 0);
    const alvo = botoes.find(el => /scan|escanear|manual/i.test(el.innerText || ''));
    if (alvo) alvo.click();
  }
  return null;
}"""
CODIGOS = re.compile(r"\b[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}\b", re.IGNORECASE)


async def _link_da_conta(pagina) -> str | None:
    try:
        return await pagina.evaluate("""() => {
          const links = [...document.querySelectorAll('a')];
          const a = links.find(el => {
            const h = el.href || '';
            return h.includes('accounts.shopify.com/accounts/') && h.includes('/redirect') && el.getClientRects().length;
          });
          return a ? a.href : null;
        }""")
    except Error:
        return None


async def _abrir_seguranca(pagina, dominio: str) -> None:
    handle = dominio.removesuffix(".myshopify.com")
    await nav.ir(pagina, f"https://admin.shopify.com/store/{handle}/settings/organization-account")
    await asyncio.sleep(2.5)
    await nav.dispensar_cookies(pagina)
    await nav.conferir_desafio(pagina)
    link = None
    fim = time.monotonic() + 75
    while time.monotonic() < fim and not link:
        link = await _link_da_conta(pagina)
        if link:
            break
        await asyncio.sleep(1.5)
        if time.monotonic() % 10 < 1.5:
            try:
                await pagina.reload()
            except Error:
                pass
    if not link:
        raise nav.ErroShopify("Não encontrei o acesso às configurações da conta Shopify.", manual=True)
    await nav.ir(pagina, link)
    await asyncio.sleep(2)
    await nav.esperar(
        pagina,
        "location.hostname === 'accounts.shopify.com' && /\\/accounts\\/\\d+\\/(personal|security)/.test(location.pathname)",
        60,
    )
    achado = re.search(r"(https://accounts\.shopify\.com/accounts/\d+)/", pagina.url)
    if achado:
        await nav.ir(pagina, achado.group(1) + "/security")
        await asyncio.sleep(2)
    if not urlsplit(pagina.url).path.endswith("/security"):
        await nav.clicar_texto(pagina, ("security", "segurança", "two-step"), alvo="a, [role=link], [role=tab]", prazo=5)
        await asyncio.sleep(2)
    await nav.conferir_desafio(pagina)


async def _segredo(pagina, prazo: float = 20) -> str | None:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        try:
            segredo = await pagina.evaluate(QR, True)
        except Error:
            segredo = None
        if segredo:
            return str(segredo)
        await asyncio.sleep(1)
    return None


async def _capturar_codigos(pagina) -> list[str]:
    corpo = await nav.texto(pagina)
    codigos = list(dict.fromkeys(cupon.upper() for cupon in CODIGOS.findall(corpo)))
    if len(codigos) < 10:
        await nav.clicar_texto(pagina, ("copy codes", "copiar códigos", "copiar codigos", "view codes", "ver códigos"),
                               alvo="button, a, [role=button]", prazo=1.5)
        await asyncio.sleep(1)
        corpo = await nav.texto(pagina)
        codigos = list(dict.fromkeys(cupon.upper() for cupon in CODIGOS.findall(corpo)))
    return codigos


async def _reiniciar_codigos(pagina) -> list[str]:
    await nav.ir(pagina, pagina.url)
    await asyncio.sleep(3)
    await nav.clicar_texto(pagina, ("regenerate codes", "gerar novos códigos", "gerar novos codigos", "recovery codes",
                                    "códigos de recuperação", "codigos de recuperacao"),
                           alvo="button, a, [role=button]", prazo=3)
    await asyncio.sleep(2)
    return await _capturar_codigos(pagina)


async def _confirmar_ativo(pagina, endereco: str) -> bool | None:
    await nav.ir(pagina, endereco)
    await asyncio.sleep(2.5)
    fim = time.monotonic() + 25
    while time.monotonic() < fim:
        await nav.conferir_desafio(pagina)
        corpo = " ".join((await nav.texto(pagina)).split())
        if ("turn off two-step" in corpo or "desativar" in corpo and "duas etapas" in corpo
                or "authentication methods on" in corpo or "métodos de autenticação ativos" in corpo):
            return True
        if "turn on two-step" in corpo or "ativar autenticação em duas etapas" in corpo:
            return False
        await asyncio.sleep(1)
    return None


async def ativar_2fa(contexto, pagina, dados: DadosConta, dominio: str, salvar_2fa) -> tuple[str, list[str]]:
    await _abrir_seguranca(pagina, dominio)
    endereco = pagina.url
    corpo = await nav.texto(pagina)
    if not any(trecho in corpo for trecho in ATIVAR):
        if any(trecho in corpo for trecho in ("two-step verification", "autenticação em duas etapas", "two-factor authentication")) and (
            "turn off" in corpo or "desativar" in corpo or "active" in corpo or "ativad" in corpo
        ):
            if not dados.totp:
                raise nav.ErroShopify("Esta conta Shopify já tem 2FA ativo, mas a chave do autenticador não está no perfil. "
                                      "Confira Logins → Shopify → 2FA.", manual=True)
            return dados.totp, []
        if not await nav.esperar_texto(pagina, ATIVAR, 20):
            raise nav.ErroShopify("Não encontrei a opção de ativar o autenticador nas configurações da Shopify.", manual=True)
    if not await nav.clicar_texto(pagina, ATIVAR, alvo="button, a, [role=button]", prazo=15):
        raise nav.ErroShopify("Não consegui abrir a ativação do autenticador na Shopify.", manual=True)
    await asyncio.sleep(2)
    segredo = await _segredo(pagina)
    if not segredo:
        raise nav.ErroShopify("Não encontrei a chave do autenticador na tela de segurança da Shopify.", manual=True)
    await salvar_2fa(segredo)
    codigo = totp_codigo.codigo(segredo)
    if not await nav.digitar(pagina, "#app_auth_tfa_code", codigo, prazo=10) and not await nav.preencher(
        pagina, ("#app_auth_tfa_code", "input[autocomplete=\"one-time-code\"]", "input[name*=\"tfa_code\"]"), codigo, prazo=5,
    ):
        raise nav.ErroShopify("Não encontrei o campo do código do autenticador na Shopify.", manual=True)
    enviou = await nav.clicar_seletor(pagina, "#enroll_tfa button[type=submit]", prazo=4000)
    if not enviou:
        try:
            enviou = bool(await pagina.evaluate(
                "() => { const f = document.querySelector('#enroll_tfa form'); if (!f) return false; f.requestSubmit(); return true; }"))
        except Error:
            enviou = False
    if not enviou:
        await nav.clicar_texto(pagina, ("turn on", "enable", "confirm", "ativar", "confirmar"),
                               alvo="button, input[type=submit], [role=button]", prazo=3)
    await asyncio.sleep(3)
    corpo = await nav.texto(pagina)
    if any(trecho in corpo for trecho in ("incorrect code", "invalid code", "código incorreto", "código inválido")):
        raise nav.ErroShopify("O código do autenticador não foi aceito na Shopify. Tente novamente.", manual=True)
    codigos = await _capturar_codigos(pagina)
    if len(codigos) < 10:
        codigos = await _reiniciar_codigos(pagina)
    ativo = await _confirmar_ativo(pagina, endereco)
    if ativo is False or (ativo is None and len(codigos) < 10):
        raise nav.ErroShopify("Não consegui confirmar a ativação do autenticador na Shopify. Confira a janela do perfil.",
                              manual=True)
    return segredo, codigos
