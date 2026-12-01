from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field

from . import listas_sugestoes
from .aquecimento_aba import ARQUIVOS, PROIBIDOS
from .aquecimento_busca_aba import BUSCA_COM_DESAFIO, BUSCA_FEITA, eh_do_google

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

MENOS_BUSCAS = 0
MAIS_BUSCAS = 2
CHANCE_NO_SITE = 1 / 3
CHANCE_DE_SEGUIR_LINK_DE_FORA = 0.3
RESULTADOS_CONSIDERADOS = 5
NO_GOOGLE = "google"
NO_SITE = "site"
DESAFIO_ANOTADO = (
    "O Google pediu para provar que não é um robô. A busca foi deixada de lado, sem tentar resolver, "
    "e o aquecimento seguiu sem buscar no Google."
)


@dataclass
class Busca:
    texto: str
    onde: str
    ponto: int


@dataclass
class Plano:
    pendentes: list[Busca] = field(default_factory=list)
    google_barrado: bool = False

    def restantes(self) -> int:
        return len(self.pendentes)

    def retirar(self, ponto: int, onde: str) -> list[Busca]:
        devidas = [busca for busca in self.pendentes if busca.onde == onde and busca.ponto <= ponto]
        self.pendentes = [busca for busca in self.pendentes if busca not in devidas]
        return devidas


def _buscas(listas: dict, pais: str, com_cidade: bool) -> list[dict]:
    itens = (listas.get(pais) or {}).get("buscas") or []
    return [item for item in itens if com_cidade or not item.get("com_cidade")]


def escolher_buscas(listas: dict | None, pais: str | None, cidade: str | None) -> list[dict]:
    listas = listas or listas_sugestoes.sugestoes()
    do_pais = _buscas(listas, (pais or "").lower(), bool(cidade))
    return do_pais or _buscas(listas, "geral", bool(cidade))


def planejar(listas: dict | None, saida: dict, total_de_sites: int, sorteio: random.Random) -> Plano:
    cidade = (saida.get("city") or "").strip()
    itens = escolher_buscas(listas, saida.get("country"), cidade)
    quantas = min(sorteio.randint(MENOS_BUSCAS, MAIS_BUSCAS), len(itens), total_de_sites)
    if quantas <= 0:
        return Plano()
    escolhidas = sorteio.sample(itens, quantas)
    pontos = sorted(sorteio.randrange(total_de_sites) for _ in escolhidas)
    pendentes = []
    for item, ponto in zip(escolhidas, pontos, strict=True):
        texto = f"{item['texto']} {cidade}" if cidade and item.get("com_cidade") else item["texto"]
        onde = NO_SITE if sorteio.random() < CHANCE_NO_SITE else NO_GOOGLE
        pendentes.append(Busca(texto, onde, ponto))
    return Plano(pendentes)


def escolher_resultado(resultados: list[dict], sorteio: random.Random) -> str | None:
    comuns = [
        resultado["url"]
        for resultado in resultados
        if not resultado.get("patrocinado")
        and not eh_do_google(resultado["url"])
        and not PROIBIDOS.search(resultado["url"])
        and not ARQUIVOS.search(resultado["url"].split("?")[0])
    ]
    return sorteio.choice(comuns[:RESULTADOS_CONSIDERADOS]) if comuns else None


def com_avisos(resultado: dict, avisos: list[str]) -> dict:
    if not avisos:
        return resultado
    return {**resultado, "mensagem": " ".join([resultado["mensagem"], *avisos]), "avisos": list(avisos)}


async def _seguir_link_de_fora(ativo, aba, orcamento: float, sorteio: random.Random, paginas) -> None:
    if ativo.parar.is_set() or sorteio.random() >= CHANCE_DE_SEGUIR_LINK_DE_FORA:
        return
    links = await aba.links_de_fora()
    if not links:
        return
    await ativo.liberar()
    chegou = await aba.clicar_em_link_de_fora(sorteio.choice(links))
    if chegou is not None:
        await paginas(ativo, aba, chegou, orcamento / 3, sorteio)


async def _buscar_no_google(ativo, aba, busca: Busca, orcamento: float, sorteio: random.Random, paginas) -> None:
    await ativo.liberar()
    estado = await aba.buscar_no_google(busca.texto)
    if eh_do_google(aba.url):
        ativo.visitas.append(aba.url)
    if estado == BUSCA_COM_DESAFIO:
        ativo.buscas.google_barrado = True
        ativo.avisos.append(DESAFIO_ANOTADO)
        return
    if estado != BUSCA_FEITA or ativo.parar.is_set():
        return
    url = escolher_resultado(await aba.resultados_do_google(), sorteio)
    await ativo.liberar()
    chegou = await aba.clicar_resultado(url) if url else None
    if chegou is None:
        return
    ativo.sorteados += 1
    ativo.visitados += 1
    await paginas(ativo, aba, chegou, orcamento, sorteio)
    await _seguir_link_de_fora(ativo, aba, orcamento, sorteio, paginas)


async def no_google(ativo, aba, ponto: int, orcamento: float, sorteio: random.Random, paginas) -> None:
    for busca in ativo.buscas.retirar(ponto, NO_GOOGLE):
        if ativo.parar.is_set() or ativo.buscas.google_barrado:
            continue
        try:
            await _buscar_no_google(ativo, aba, busca, orcamento, sorteio, paginas)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Aquecimento do perfil %s: a busca no Google falhou: %s", ativo.perfil_id, erro)


async def _buscar_no_site(ativo, aba, busca: Busca, url: str, orcamento: float, sorteio: random.Random, paginas):
    await ativo.liberar()
    if await aba.ir(url) is None:
        return
    await aba.aceitar_avisos()
    await ativo.liberar()
    if not await aba.buscar_no_site(busca.texto):
        return
    links = await aba.links_do_site()
    if links:
        await ativo.liberar()
        await aba.clicar_em(sorteio.choice(links))
    await paginas(ativo, aba, aba.url, orcamento / 2, sorteio)


async def no_site(ativo, aba, ponto: int, url: str, orcamento: float, sorteio: random.Random, paginas) -> None:
    for busca in ativo.buscas.retirar(ponto, NO_SITE):
        if ativo.parar.is_set():
            continue
        try:
            await _buscar_no_site(ativo, aba, busca, url, orcamento, sorteio, paginas)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Aquecimento do perfil %s: a busca no site falhou: %s", ativo.perfil_id, erro)
