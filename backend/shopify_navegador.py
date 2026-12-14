from __future__ import annotations

import asyncio
import time

from playwright.async_api import Error


class ErroShopify(Exception):
    def __init__(self, mensagem: str, *, manual: bool = False):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.manual = manual


def _lista(seletores) -> tuple[str, ...]:
    return (seletores,) if isinstance(seletores, str) else tuple(seletores)


TEXTO_DA_PAGINA = r"""() => {
  const partes = [];
  const juntar = raiz => {
    for (const el of raiz.querySelectorAll('*')) if (el.shadowRoot) {
      const trechos = [...el.shadowRoot.querySelectorAll('*')]
        .filter(item => item.getClientRects().length > 0)
        .map(item => item.innerText || '');
      if (trechos.some(trecho => trecho.trim())) partes.push(trechos.join(' '));
      juntar(el.shadowRoot);
    }
  };
  if (document.body) partes.push(document.body.innerText || '');
  juntar(document);
  return partes.join(' ').toLowerCase();
}"""


async def texto(pagina) -> str:
    try:
        return await pagina.evaluate(TEXTO_DA_PAGINA)
    except Error:
        return ""


async def ir(pagina, url: str, prazo: int = 45000) -> None:
    try:
        await pagina.goto(url, wait_until="domcontentloaded", timeout=prazo)
    except Error:
        pass


async def esperar(pagina, condicao: str, prazo: float, intervalo: float = 0.5) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        try:
            if await pagina.evaluate(condicao):
                return True
        except Error:
            pass
        await asyncio.sleep(intervalo)
    return False


async def esperar_texto(pagina, trechos: tuple[str, ...], prazo: float, intervalo: float = 0.5) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        corpo = await texto(pagina)
        if any(trecho in corpo for trecho in trechos):
            return True
        await asyncio.sleep(intervalo)
    return False


async def esperar_seletor(pagina, seletores, prazo: float, intervalo: float = 0.5) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        for seletor in _lista(seletores):
            try:
                campo = pagina.locator(seletor).first
                if await campo.count() and await campo.is_visible():
                    return True
            except Error:
                continue
        await asyncio.sleep(intervalo)
    return False


CLICAR_TEXTO = r"""([rotulos, alvo]) => {
  const normal = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const visivel = el => {
    if (!el || !el.getClientRects().length) return false;
    const st = getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none' && st.pointerEvents !== 'none';
  };
  const encontrados = [];
  const juntar = raiz => {
    for (const el of raiz.querySelectorAll(alvo)) {
      if (!visivel(el) || el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
      const t = normal(el.innerText || el.value || el.getAttribute('aria-label') || '');
      if (t) encontrados.push({el, t});
    }
    for (const el of raiz.querySelectorAll('*')) if (el.shadowRoot) juntar(el.shadowRoot);
  };
  juntar(document);
  for (const rotulo of rotulos) {
    const alvoTexto = normal(rotulo);
    const achados = encontrados.filter(({t}) => t === alvoTexto || t.includes(alvoTexto))
      .sort((a, b) => a.t.length - b.t.length);
    if (!achados.length) continue;
    const {el} = achados[0];
    el.scrollIntoView({block: 'center', inline: 'center'});
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    return {x: r.left + r.width / 2, y: r.top + r.height / 2};
  }
  return null;
}"""

ALVO_CLIQUE = ("button, a, [role=button], [role=link], [role=menuitem], [role=option], [role=tab], "
               "[role=combobox], li")


async def clicar_texto(pagina, rotulos, *, alvo: str = ALVO_CLIQUE, prazo: float = 0,
                       intervalo: float = 0.4) -> bool:
    fim = time.monotonic() + prazo
    rotulos = list(rotulos)
    while True:
        try:
            posicao = await pagina.evaluate(CLICAR_TEXTO, [rotulos, alvo])
        except Error:
            posicao = None
        if posicao:
            try:
                await pagina.bring_to_front()
                await pagina.mouse.click(posicao["x"], posicao["y"])
                return True
            except Error:
                return False
        if time.monotonic() >= fim:
            return False
        await asyncio.sleep(intervalo)


async def clicar_seletor(pagina, seletor: str, prazo: int = 5000) -> bool:
    try:
        botoes = pagina.locator(seletor)
        for indice in range(min(await botoes.count(), 8)):
            botao = botoes.nth(indice)
            if await botao.is_visible() and await botao.is_enabled():
                await botao.click(timeout=prazo)
                return True
    except Error:
        pass
    return False


async def clicar_quando_habilitado(pagina, seletor: str, rotulos, prazo: float = 25) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        if await clicar_seletor(pagina, seletor, prazo=1000):
            return True
        if await clicar_texto(pagina, rotulos, alvo="button, input[type=submit], [role=button]", prazo=0):
            return True
        await asyncio.sleep(0.4)
    return False


async def preencher(pagina, seletores, valor: str, *, prazo: float = 0, intervalo: float = 0.4) -> bool:
    fim = time.monotonic() + prazo
    seletores = _lista(seletores)
    while True:
        for seletor in seletores:
            try:
                campos = pagina.locator(seletor)
                for indice in range(min(await campos.count(), 6)):
                    campo = campos.nth(indice)
                    if await campo.is_visible() and await campo.is_enabled():
                        await campo.fill(valor, timeout=3000)
                        return True
            except Error:
                continue
        if time.monotonic() >= fim:
            return False
        await asyncio.sleep(intervalo)


CAMPO_POR_ROTULO = r"""(rotulos) => {
  const visivel = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const normal = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const campos = [];
  const juntar = raiz => {
    for (const el of raiz.querySelectorAll('input, textarea')) campos.push(el);
    for (const el of raiz.querySelectorAll('*')) if (el.shadowRoot) juntar(el.shadowRoot);
  };
  juntar(document);
  for (const rotulo of rotulos) {
    const alvo = normal(rotulo);
    for (const el of campos) {
      if (!visivel(el) || el.disabled || el.readOnly) continue;
      const rotulosDoCampo = [el.getAttribute('aria-label'), el.placeholder, el.name, el.id,
        ...Array.from(el.labels || [], label => label.innerText)]
        .map(normal).join(' ');
      if (rotulosDoCampo.includes(alvo)) return el;
    }
  }
  return null;
}"""


async def preencher_por_rotulo(pagina, rotulos, valor: str, *, prazo: float = 5, intervalo: float = 0.5) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        handle = None
        try:
            handle = await pagina.evaluate_handle(CAMPO_POR_ROTULO, list(rotulos))
            campo = handle.as_element()
            if campo is not None:
                await campo.fill(valor, timeout=3000)
                return True
        except Error:
            pass
        finally:
            if handle is not None:
                await handle.dispose()
        await asyncio.sleep(intervalo)
    return False


async def digitar(pagina, seletor: str, valor: str, *, prazo: float = 0, intervalo: float = 0.4) -> bool:
    fim = time.monotonic() + prazo
    while True:
        try:
            campos = pagina.locator(seletor)
            for indice in range(min(await campos.count(), 6)):
                campo = campos.nth(indice)
                if not await campo.is_visible() or not await campo.is_enabled():
                    continue
                await campo.click(timeout=2500)
                await pagina.keyboard.press("ControlOrMeta+A")
                await pagina.keyboard.press("Backspace")
                await campo.press_sequentially(valor, delay=25)
                return True
        except Error:
            pass
        if time.monotonic() >= fim:
            return False
        await asyncio.sleep(intervalo)


async def dispensar_cookies(pagina) -> None:
    await clicar_texto(
        pagina,
        ("reject all", "reject", "accept all", "accept", "recusar", "aceitar", "ok"),
        alvo="button, [role=button]",
        prazo=1.5,
    )


async def conferir_desafio(pagina, prazo: float = 240) -> None:
    marcas = (
        "just a moment", "checking your browser", "connection needs to be verified",
        "verify you are human", "verify you are not a robot", "prove you are human",
        "complete the security check",
    )
    fim = time.monotonic() + prazo
    avisou = False
    while True:
        corpo = await texto(pagina)
        try:
            titulo = (await pagina.title()).lower()
        except Error:
            titulo = ""
        if not any(marca in corpo for marca in marcas) and "just a moment" not in titulo:
            return
        if not avisou:
            try:
                await pagina.bring_to_front()
            except Error:
                pass
            avisou = True
        if time.monotonic() >= fim:
            raise ErroShopify("A Shopify pediu uma verificação humana. Resolva na janela do perfil e tente de novo.",
                              manual=True)
        await asyncio.sleep(2)
