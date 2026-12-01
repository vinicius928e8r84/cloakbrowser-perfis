from __future__ import annotations

import asyncio
import logging
import re
from urllib.parse import urljoin, urlsplit

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

PRAZO_DA_PAGINA_MS = 30000
PRAZO_DO_CLIQUE_MS = 5000
MAXIMO_DE_ANCORAS = 40
PERMISSOES = ("geolocation", "notifications", "midi", "audioCapture", "videoCapture", "clipboardReadWrite")

COOKIES = re.compile(
    r"^\s*(aceitar( todos| tudo)?( os cookies)?|aceito|concordo( e continuar)?|accept( all)?( cookies)?"
    r"|allow all|i agree|agree|got it|entendi)\s*$",
    re.IGNORECASE,
)
IDADE = re.compile(
    r"(tenho|sou).{0,25}(18|maior)|maior de (18|idade)|18\s*\+|(over|older than) 18|18 (anos|years)|i am (over )?18",
    re.IGNORECASE,
)
ARQUIVOS = re.compile(
    r"\.(pdf|zip|rar|7z|gz|tar|dmg|pkg|exe|msi|apk|iso|csv|xlsx?|docx?|pptx?|mp3|mp4|mov|avi)$", re.IGNORECASE
)
PROIBIDOS = re.compile(
    r"login|log-in|signin|sign-in|signup|sign-up|register|registr|cadastr|entrar|account|conta|senha|password"
    r"|checkout|cart|carrinho|comprar|compra|buy|purchase|pagamento|payment|subscribe|assine|assinar|assinatura"
    r"|download|baixar|settings|configura|logout|sair|doubleclick|adclick|adserver|googleads|/ads?/|sponsor|utm_medium=cpc",
    re.IGNORECASE,
)


def _mesmo_site(a: str, b: str) -> bool:
    def nome(url: str) -> str:
        return (urlsplit(url).hostname or "").removeprefix("www.")

    return nome(a) == nome(b) != ""


class AbaPlaywright:
    def __init__(self, pagina):
        self.pagina = pagina
        self._ancoras: dict[str, int] = {}

    @property
    def url(self) -> str:
        return self.pagina.url

    async def ir(self, url: str) -> str | None:
        try:
            resposta = await self.pagina.goto(url, wait_until="domcontentloaded", timeout=PRAZO_DA_PAGINA_MS)
        except Exception as erro:  # noqa: BLE001
            logger.info("Aquecimento: %s não abriu: %s", url, erro)
            return None
        if resposta is None or resposta.status >= 400:
            return None
        return self.pagina.url

    async def _clicar_botao(self, padrao: re.Pattern) -> bool:
        try:
            botoes = self.pagina.get_by_role("button", name=padrao)
            if await botoes.count() == 0:
                return False
            await botoes.first.click(timeout=PRAZO_DO_CLIQUE_MS)
            return True
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: o botão não foi clicado: %s", erro)
            return False

    async def aceitar_avisos(self) -> None:
        await self._clicar_botao(COOKIES)
        await self._clicar_botao(IDADE)

    async def rolar(self, pixels: int) -> None:
        try:
            await self.pagina.mouse.wheel(0, pixels)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: a rolagem falhou: %s", erro)

    async def links_do_site(self) -> list[str]:
        achados: dict[str, int] = {}
        try:
            ancoras = self.pagina.locator("a[href]")
            total = min(await ancoras.count(), MAXIMO_DE_ANCORAS)
            for indice in range(total):
                ancora = ancoras.nth(indice)
                if (await ancora.get_attribute("rel") or "").lower().find("sponsored") >= 0:
                    continue
                url = urljoin(self.url, (await ancora.get_attribute("href") or "").strip())
                partes = urlsplit(url)
                if partes.scheme not in ("http", "https") or not _mesmo_site(url, self.url):
                    continue
                if ARQUIVOS.search(partes.path) or PROIBIDOS.search(url) or url.split("#")[0] == self.url.split("#")[0]:
                    continue
                achados.setdefault(url, indice)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: não li os links: %s", erro)
        self._ancoras = achados
        return list(achados)

    async def clicar_em(self, url: str) -> str | None:
        indice = self._ancoras.get(url)
        if indice is None:
            return None
        try:
            await self.pagina.locator("a[href]").nth(indice).click(timeout=PRAZO_DO_CLIQUE_MS)
            await self.pagina.wait_for_load_state("domcontentloaded", timeout=PRAZO_DA_PAGINA_MS)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: o clique não levou a lugar nenhum: %s", erro)
            return None
        return self.pagina.url if _mesmo_site(self.pagina.url, url) else None

    async def fechar(self) -> None:
        try:
            await self.pagina.close()
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: a aba não fechou: %s", erro)


async def _dispensar(dialogo) -> None:
    try:
        await dialogo.dismiss()
    except Exception as erro:  # noqa: BLE001
        logger.debug("Aquecimento: o aviso da página não fechou: %s", erro)


async def _cancelar(download) -> None:
    try:
        await download.cancel()
    except Exception as erro:  # noqa: BLE001
        logger.debug("Aquecimento: o download não foi cancelado: %s", erro)


async def _fechar_aba_de_fora(pagina) -> None:
    try:
        await pagina.close()
    except Exception as erro:  # noqa: BLE001
        logger.debug("Aquecimento: a aba de fora não fechou: %s", erro)


async def _recusar_permissoes(contexto, pagina) -> None:
    try:
        sessao = await contexto.new_cdp_session(pagina)
        for nome in PERMISSOES:
            await sessao.send("Browser.setPermission", {"permission": {"name": nome}, "setting": "denied"})
    except Exception as erro:  # noqa: BLE001
        logger.debug("Aquecimento: não consegui recusar as permissões: %s", erro)


async def abrir_aba(contexto) -> AbaPlaywright:
    pagina = await contexto.new_page()
    pagina.on("dialog", lambda dialogo: asyncio.ensure_future(_dispensar(dialogo)))
    pagina.on("download", lambda download: asyncio.ensure_future(_cancelar(download)))
    contexto.on(
        "page",
        lambda outra: None if outra is pagina else asyncio.ensure_future(_fechar_aba_de_fora(outra)),
    )
    await _recusar_permissoes(contexto, pagina)
    from .aquecimento_busca_aba import AbaComBuscas

    return AbaComBuscas(pagina)
