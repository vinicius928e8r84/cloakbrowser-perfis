from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field

from cloakbrowser.license import CloakBrowserLicenseError
from fastapi import HTTPException

from . import (
    aquecimento_aba,
    aquecimento_busca,
    aquecimento_falhas,
    aquecimento_marca,
    aquecimento_pais,
    aquecimento_sorteio,
    browser_manager,
    listas_comuns,
)
from . import database as db
from .browser_instance import browser_mgr
from .profile_os import pode_abrir

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

DURACAO_EM_SEGUNDOS = 600
PAGINAS_POR_SITE = (1, 3)
PASSO_MAXIMO = 5.0
PROXY_FORA = "O proxy não respondeu, então o perfil não foi aquecido. Confira o proxy e tente de novo."
JA_ABERTO = "Este perfil já está aberto ou aquecendo. Feche-o antes de aquecer."
ARQUIVADO = "Este perfil está arquivado, então não pode ser aquecido."


class PerfilQueAbreComHumano(dict):
    def update(self, *args, **campos) -> None:
        super().update(*args, **campos)
        self["humanize"] = True


@dataclass
class Aquecimento:
    perfil_id: str
    sorteados: int
    site: int = 0
    visitados: int = 0
    fase: str = "abrindo"
    parar: asyncio.Event = field(default_factory=asyncio.Event)
    visitas: list[str] = field(default_factory=list)
    tarefa: asyncio.Task | None = None
    buscas: aquecimento_busca.Plano = field(default_factory=aquecimento_busca.Plano)
    avisos: list[str] = field(default_factory=list)


_ativos: dict[str, Aquecimento] = {}
_ultimos: dict[str, dict] = {}


async def _esperar(segundos: float) -> None:
    await asyncio.sleep(segundos)


def _relogio() -> float:
    return time.monotonic()


def _sorteio() -> random.Random:
    return random.Random()


def estado(perfil_id: str) -> dict:
    ativo = _ativos.get(perfil_id)
    andamento = None
    if ativo is not None:
        andamento = {"fase": ativo.fase, "site": ativo.site, "de": ativo.sorteados, "visitados": ativo.visitados}
    return {
        "marca": aquecimento_marca.marca(perfil_id),
        "andamento": andamento,
        "ultimo": _ultimos.get(perfil_id),
    }


def parar(perfil_id: str) -> bool:
    ativo = _ativos.get(perfil_id)
    if ativo is None:
        return False
    ativo.parar.set()
    return True


async def esperar_fim(perfil_id: str) -> dict:
    ativo = _ativos.get(perfil_id)
    if ativo is not None and ativo.tarefa is not None:
        await asyncio.wait([ativo.tarefa])
    return _ultimos.get(perfil_id) or {"contou": False, "mensagem": "O aquecimento foi interrompido e não contou."}


async def _conferir_proxy(perfil: dict) -> dict:
    if not perfil.get("proxy"):
        return {}
    try:
        saida = await browser_manager.test_proxy(perfil["proxy"])
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro
    if not saida.get("ok"):
        raise HTTPException(409, PROXY_FORA)
    recusa = aquecimento_pais.conferir(perfil, saida)
    if recusa:
        raise HTTPException(409, recusa)
    return saida


async def _abrir(perfil: dict):
    try:
        return await browser_mgr.launch(PerfilQueAbreComHumano({**perfil, "humanize": True}))
    except HTTPException:
        raise
    except CloakBrowserLicenseError as erro:
        logger.warning("Aquecimento: a licença recusou abrir o perfil %s: %s", perfil["id"], erro)
        detalhe = browser_manager.license_error_detail(erro)
        raise HTTPException(402 if browser_manager.is_seat_limit_error(erro) else 403, detalhe) from erro
    except browser_manager.ProfileBusyError as erro:
        raise HTTPException(409, str(erro)) from erro
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro
    except Exception as erro:
        logger.exception("Aquecimento: não consegui abrir o perfil %s", perfil["id"])
        raise HTTPException(500, "Não consegui abrir o perfil para aquecer.") from erro


async def iniciar(perfil_id: str) -> dict:
    perfil = db.get_profile(perfil_id)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado.")
    if perfil.get("archived_at"):
        raise HTTPException(409, ARQUIVADO)
    if perfil_id in _ativos or browser_mgr.is_active(perfil_id):
        raise HTTPException(409, JA_ABERTO)
    try:
        await pode_abrir(perfil, browser_mgr.runtime.host_os)
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro
    saida = await _conferir_proxy(perfil)
    resposta = await asyncio.to_thread(listas_comuns.conferir)
    itens = aquecimento_sorteio.escolher_lista(resposta.get("listas"), saida.get("country"))
    if not itens:
        raise HTTPException(409, aquecimento_sorteio.LISTA_VAZIA)
    escolhidos, reservas = aquecimento_sorteio.sortear(itens, _sorteio())
    ativo = Aquecimento(perfil_id, len(escolhidos))
    ativo.buscas = aquecimento_busca.planejar(resposta.get("listas"), saida, len(escolhidos), _sorteio())
    _ativos[perfil_id] = ativo
    _ultimos.pop(perfil_id, None)
    try:
        rodando = await _abrir(perfil)
    except BaseException:
        _ativos.pop(perfil_id, None)
        raise
    ativo.tarefa = asyncio.ensure_future(_rodar(ativo, rodando, escolhidos, reservas))
    return estado(perfil_id)


async def _rodar(ativo: Aquecimento, rodando, escolhidos: list[str], reservas: list[str]) -> None:
    aba = None
    resultado = {"contou": False, "mensagem": "O aquecimento foi interrompido e não contou."}
    try:
        ativo.fase = "aquecendo"
        aba = await aquecimento_aba.abrir_aba(rodando.context)
        await _roteiro(ativo, aba, escolhidos, reservas)
        resultado = aquecimento_busca.com_avisos(_resultado(ativo), ativo.avisos)
    except Exception as erro:  # noqa: BLE001
        logger.warning("Aquecimento do perfil %s interrompido: %s", ativo.perfil_id, erro)
    finally:
        ativo.fase = "enviando"
        if aba is not None:
            await aba.fechar()
        if resultado["contou"]:
            try:
                aquecimento_marca.registrar(ativo.perfil_id, ativo.visitas)
            except OSError as erro:
                logger.error("Aquecimento do perfil %s: não gravei a marca: %s", ativo.perfil_id, erro)
                resultado = {"contou": False, "mensagem": "Não consegui gravar a marca do aquecimento."}
        try:
            await browser_mgr.stop(ativo.perfil_id)
        finally:
            _ultimos[ativo.perfil_id] = resultado
            _ativos.pop(ativo.perfil_id, None)


def _resultado(ativo: Aquecimento) -> dict:
    visitados, sorteados = ativo.visitados, ativo.sorteados
    if ativo.parar.is_set():
        return {"contou": False, "mensagem": f"Aquecimento parado com {visitados} de {sorteados} sites. Não contou."}
    if visitados * 2 >= sorteados:
        return {
            "contou": True,
            "mensagem": f"Aquecimento concluído: {visitados} de {sorteados} sites visitados. Contou como um dia.",
        }
    return {
        "contou": False,
        "mensagem": f"Aquecimento terminou com só {visitados} de {sorteados} sites visitados. Não contou.",
    }


async def _pausa(ativo: Aquecimento, segundos: float) -> None:
    restante = segundos
    while restante > 0 and not ativo.parar.is_set():
        passo = min(restante, PASSO_MAXIMO)
        await _esperar(passo)
        restante -= passo


async def _ler_pagina(ativo: Aquecimento, aba, segundos: float, sorteio: random.Random) -> None:
    fim = _relogio() + segundos
    await aba.aceitar_avisos()
    while _relogio() < fim and not ativo.parar.is_set():
        await aba.rolar(sorteio.randint(150, 700))
        await _pausa(ativo, min(sorteio.uniform(1.0, 4.0), max(fim - _relogio(), 0)))


async def _visitar(ativo: Aquecimento, aba, url: str, orcamento: float, sorteio: random.Random) -> bool:
    chegou = await aba.ir(url)
    if chegou is None:
        return False
    await _paginas(ativo, aba, chegou, orcamento, sorteio)
    return True


async def _paginas(ativo: Aquecimento, aba, chegou: str, orcamento: float, sorteio: random.Random) -> None:
    ativo.visitas.append(chegou)
    paginas = sorteio.randint(*PAGINAS_POR_SITE)
    for numero in range(paginas):
        await _ler_pagina(ativo, aba, orcamento / paginas, sorteio)
        if numero == paginas - 1 or ativo.parar.is_set():
            break
        links = await aba.links_do_site()
        if not links:
            break
        alvo = sorteio.choice(links)
        seguiu = await aba.clicar_em(alvo) if sorteio.random() < 0.5 else await aba.ir(alvo)
        if seguiu is None:
            break
        ativo.visitas.append(seguiu)


async def _roteiro(ativo: Aquecimento, aba, escolhidos: list[str], reservas: list[str]) -> None:
    sorteio = _sorteio()
    fila, reservas = list(escolhidos), list(reservas)
    inicio = _relogio()
    sites_feitos = 0
    while fila and not ativo.parar.is_set():
        ativo.site = sites_feitos + 1
        restante = max(DURACAO_EM_SEGUNDOS - (_relogio() - inicio), 0)
        orcamento = restante / (len(fila) + ativo.buscas.restantes())
        await aquecimento_busca.no_google(ativo, aba, sites_feitos, orcamento, sorteio, _paginas)
        site = fila.pop(0)
        url = aquecimento_sorteio.url_do_site(site)
        funcionou = await _visitar(ativo, aba, url, orcamento, sorteio)
        aquecimento_falhas.registrar(site, funcionou)
        if funcionou:
            ativo.visitados += 1
            await aquecimento_busca.no_site(ativo, aba, sites_feitos, url, orcamento, sorteio, _paginas)
        elif reservas:
            fila.insert(0, reservas.pop(0))
            continue
        sites_feitos += 1
