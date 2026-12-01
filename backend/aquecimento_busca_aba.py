from __future__ import annotations

import logging
import re
from urllib.parse import urljoin, urlsplit

from .aquecimento_aba import (
    ARQUIVOS,
    MAXIMO_DE_ANCORAS,
    PRAZO_DA_PAGINA_MS,
    PRAZO_DO_CLIQUE_MS,
    PROIBIDOS,
    AbaPlaywright,
    _mesmo_site,
)

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

ENDERECO_DO_GOOGLE = "https://www.google.com/"
PRAZO_DOS_RESULTADOS_MS = 10000
MAXIMO_DE_RESULTADOS = 30
CAIXA_DO_GOOGLE = "textarea[name=q], input[name=q]"
CAIXA_DO_SITE = (
    "input[type=search], [role=search] input[type=text], [role=search] input:not([type]), "
    "input[name=q], input[name=s], input[name=query], input[name=search]"
)
RESULTADOS_DO_GOOGLE = "#rso a:has(h3)"
DENTRO_DE_ANUNCIO = (
    "xpath=ancestor-or-self::*[@data-text-ad or @data-ta-slot or @id='tads' or @id='tadsb' "
    "or @id='tvcap' or @id='bottomads']"
)
PEDIDO_DE_DESAFIO = "iframe[src*='recaptcha'], #captcha-form, form[action*='sorry']"
DESAFIO_NO_ENDERECO = re.compile(r"/sorry/|recaptcha", re.IGNORECASE)
DESAFIO_NO_TEXTO = re.compile(
    r"não sou um robô|nao sou um robo|not a robot|unusual traffic|tráfego incomum|trafego incomum",
    re.IGNORECASE,
)
ANUNCIO_NO_ENDERECO = re.compile(r"/aclk|googleadservices|doubleclick|/pagead/", re.IGNORECASE)
HOSPEDEIRO_DO_GOOGLE = re.compile(r"(^|\.)google\.[a-z.]+$", re.IGNORECASE)

BUSCA_FEITA = "feita"
BUSCA_COM_DESAFIO = "desafio"
BUSCA_FALHOU = "falhou"


def eh_do_google(url: str) -> bool:
    return bool(HOSPEDEIRO_DO_GOOGLE.search(urlsplit(url).hostname or ""))


def resultado_patrocinado(href: str, rel: str | None, em_anuncio: bool) -> bool:
    return em_anuncio or "sponsored" in (rel or "").lower() or bool(ANUNCIO_NO_ENDERECO.search(href))


class AbaComBuscas(AbaPlaywright):
    def __init__(self, pagina, observador=None):
        super().__init__(pagina, observador)
        self._resultados: dict[str, int] = {}

    async def _digitar_e_enviar(self, seletor: str, texto: str) -> bool:
        try:
            caixa = self.pagina.locator(seletor).first
            with self._agindo():
                await caixa.click(timeout=PRAZO_DO_CLIQUE_MS)
                await caixa.press_sequentially(texto)
                await caixa.press("Enter")
                await self.pagina.wait_for_load_state("domcontentloaded", timeout=PRAZO_DA_PAGINA_MS)
        except Exception as erro:  # noqa: BLE001
            logger.info("Aquecimento: não consegui digitar a busca: %s", erro)
            return False
        return True

    async def tem_desafio(self) -> bool:
        if DESAFIO_NO_ENDERECO.search(self.url):
            return True
        try:
            if await self.pagina.locator(PEDIDO_DE_DESAFIO).count() > 0:
                return True
            if await self.pagina.locator("#rso").count() > 0:
                return False
            return await self.pagina.get_by_text(DESAFIO_NO_TEXTO).count() > 0
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: não consegui conferir o desafio: %s", erro)
            return False

    async def buscar_no_google(self, texto: str) -> str:
        chegou = await self.ir(ENDERECO_DO_GOOGLE)
        if await self.tem_desafio():
            return BUSCA_COM_DESAFIO
        if chegou is None:
            return BUSCA_FALHOU
        await self.aceitar_avisos()
        if not await self._digitar_e_enviar(CAIXA_DO_GOOGLE, texto):
            return BUSCA_COM_DESAFIO if await self.tem_desafio() else BUSCA_FALHOU
        try:
            await self.pagina.locator("#rso").first.wait_for(timeout=PRAZO_DOS_RESULTADOS_MS)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: os resultados não apareceram: %s", erro)
        return BUSCA_COM_DESAFIO if await self.tem_desafio() else BUSCA_FEITA

    async def resultados_do_google(self) -> list[dict]:
        achados: dict[str, dict] = {}
        indices: dict[str, int] = {}
        try:
            ancoras = self.pagina.locator(RESULTADOS_DO_GOOGLE)
            total = min(await ancoras.count(), MAXIMO_DE_RESULTADOS)
            for indice in range(total):
                ancora = ancoras.nth(indice)
                href = urljoin(self.url, (await ancora.get_attribute("href") or "").strip())
                if urlsplit(href).scheme not in ("http", "https") or eh_do_google(href):
                    continue
                em_anuncio = await ancora.locator(DENTRO_DE_ANUNCIO).count() > 0
                patrocinado = resultado_patrocinado(href, await ancora.get_attribute("rel"), em_anuncio)
                anterior = achados.get(href)
                if anterior is None or (anterior["patrocinado"] and not patrocinado):
                    achados[href] = {"url": href, "patrocinado": patrocinado}
                    indices[href] = indice
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: não li os resultados: %s", erro)
        self._resultados = indices
        return list(achados.values())

    async def clicar_resultado(self, url: str) -> str | None:
        indice = self._resultados.get(url)
        if indice is None:
            return None
        try:
            with self._agindo():
                await self.pagina.locator(RESULTADOS_DO_GOOGLE).nth(indice).click(timeout=PRAZO_DO_CLIQUE_MS)
                await self.pagina.wait_for_load_state("domcontentloaded", timeout=PRAZO_DA_PAGINA_MS)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: o resultado não abriu: %s", erro)
            return None
        return None if eh_do_google(self.pagina.url) else self.pagina.url

    async def buscar_no_site(self, texto: str) -> bool:
        return await self._digitar_e_enviar(CAIXA_DO_SITE, texto)

    async def links_de_fora(self) -> list[str]:
        achados: dict[str, int] = {}
        try:
            ancoras = self.pagina.locator("a[href]")
            total = min(await ancoras.count(), MAXIMO_DE_ANCORAS)
            for indice in range(total):
                ancora = ancoras.nth(indice)
                if "sponsored" in (await ancora.get_attribute("rel") or "").lower():
                    continue
                url = urljoin(self.url, (await ancora.get_attribute("href") or "").strip())
                partes = urlsplit(url)
                if partes.scheme not in ("http", "https") or _mesmo_site(url, self.url) or eh_do_google(url):
                    continue
                if ARQUIVOS.search(partes.path) or PROIBIDOS.search(url) or ANUNCIO_NO_ENDERECO.search(url):
                    continue
                achados.setdefault(url, indice)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: não li os links de fora: %s", erro)
        self._ancoras = achados
        return list(achados)

    async def clicar_em_link_de_fora(self, url: str) -> str | None:
        indice = self._ancoras.get(url)
        if indice is None:
            return None
        origem = self.url
        try:
            with self._agindo():
                await self.pagina.locator("a[href]").nth(indice).click(timeout=PRAZO_DO_CLIQUE_MS)
                await self.pagina.wait_for_load_state("domcontentloaded", timeout=PRAZO_DA_PAGINA_MS)
        except Exception as erro:  # noqa: BLE001
            logger.debug("Aquecimento: o link de fora não abriu: %s", erro)
            return None
        return None if _mesmo_site(self.pagina.url, origem) else self.pagina.url
