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
    aquecimento_cronograma,
    aquecimento_falhas,
    aquecimento_email,
    aquecimento_janela,
    aquecimento_mao,
    aquecimento_marca,
    aquecimento_pais,
    aquecimento_sorteio,
    browser_manager,
    gostos_aquecimento,
    listas_comuns,
)
from . import database as db
from .browser_instance import browser_mgr
from .opcoes_lote import OpcoesLote
from .profile_os import PerfilParaAquecimento, pode_abrir

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

DURACAO_EM_SEGUNDOS = 600
PAGINAS_POR_SITE = (1, 3)
PASSO_MAXIMO = 5.0
MARGEM_EM_SEGUNDOS = 0.001
PROXY_FORA = "O proxy não respondeu, então o perfil não foi aquecido. Confira o proxy e tente de novo."
JA_ABERTO = "Este perfil já está aberto ou aquecendo. Feche-o antes de aquecer."
ARQUIVADO = "Este perfil está arquivado, então não pode ser aquecido."


@dataclass
class Aquecimento:
    perfil_id: str
    sorteados: int
    site: int = 0
    visitados: int = 0
    fase: str = "abrindo"
    parar: asyncio.Event = field(default_factory=asyncio.Event)
    mao: aquecimento_mao.Mao = field(default_factory=lambda: aquecimento_mao.Mao(lambda: _relogio()))
    aba: object | None = None
    frente: str | None = None
    aplicativo: object | None = None
    janela_aberta: bool = False
    visitas: list[str] = field(default_factory=list)
    tarefa: asyncio.Task | None = None
    buscas: aquecimento_busca.Plano = field(default_factory=aquecimento_busca.Plano)
    avisos: list[str] = field(default_factory=list)
    notas: dict = field(default_factory=dict)
    opcoes: OpcoesLote | None = None
    email: aquecimento_email.EmailDoPerfil | None = field(default=None, repr=False)

    async def liberar(self) -> None:
        await _liberar(self)


_ativos: dict[str, Aquecimento] = {}
_ultimos: dict[str, dict] = {}
_notas: dict[str, dict] = {}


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
        fase = "pausado" if ativo.mao.pausada() else ativo.fase
        andamento = {"fase": fase, "site": ativo.site, "de": ativo.sorteados, "visitados": ativo.visitados}
        if ativo.aplicativo is not None and ativo.fase != "enviando":
            andamento["pode_mostrar_janela"] = True
    return {
        "marca": aquecimento_marca.marca(perfil_id),
        "andamento": andamento,
        "ultimo": _ultimos.get(perfil_id),
        "cronograma": aquecimento_cronograma.tipo(perfil_id),
    }


async def mostrar_janela(perfil_id: str) -> None:
    ativo = _ativos.get(perfil_id)
    rodando = browser_mgr.running.get(perfil_id)
    if not rodando or (ativo and ativo.fase == "enviando"):
        raise HTTPException(409, "A sessão deste perfil já está encerrando ou foi fechada.")
    app = ativo.aplicativo if ativo else None
    if app is None:
        app = await aquecimento_janela.aplicativo_do_perfil(rodando.cdp_port)
    if app is None or browser_mgr.running.get(perfil_id) is not rodando:
        raise HTTPException(409, "A janela deste perfil não está disponível.")
    app.unhide()
    if not app.activateWithOptions_(2):
        raise HTTPException(409, "Não consegui trazer a janela do perfil para a frente.")
    if ativo:
        ativo.janela_aberta = True
        ativo.frente = None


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


def notas_do_fim(perfil_id: str) -> dict:
    return dict(_notas.get(perfil_id) or {})


def assumir(perfil_id: str) -> bool:
    ativo = _ativos.get(perfil_id)
    if ativo is None or ativo.fase != "aquecendo":
        return False
    ativo.mao.assumir()
    return True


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
        return await browser_mgr.launch(PerfilParaAquecimento({**perfil, "humanize": True}))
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


async def iniciar(perfil_id: str, *, opcoes: OpcoesLote | None = None,
                  email: aquecimento_email.EmailDoPerfil | None = None) -> dict:
    perfil = db.get_profile(perfil_id)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado.")
    if perfil.get("archived_at"):
        raise HTTPException(409, ARQUIVADO)
    if perfil_id in _ativos or browser_mgr.is_active(perfil_id):
        raise HTTPException(409, JA_ABERTO)
    try:
        await pode_abrir(PerfilParaAquecimento(perfil), browser_mgr.runtime.host_os)
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro
    saida = await _conferir_proxy(perfil)
    resposta = await asyncio.to_thread(listas_comuns.conferir)
    padrao = opcoes and opcoes.urls_padrao
    itens = aquecimento_sorteio.escolher_lista(resposta.get("listas"), None if padrao else saida.get("country"))
    if not itens:
        raise HTTPException(409, aquecimento_sorteio.LISTA_VAZIA)
    preparo = await asyncio.to_thread(gostos_aquecimento.preparar, perfil, saida)
    if padrao:
        destinos = [site["texto"] for site in itens]
    else:
        escolhidos, reservas = aquecimento_sorteio.sortear(itens, _sorteio(), preparo.gostos)
        destinos = escolhidos + reservas
    if opcoes:
        escolhidos = destinos[:opcoes.total_urls]
        reservas = []
    ativo = Aquecimento(perfil_id, len(escolhidos), notas=preparo.notas(), opcoes=opcoes, email=email)
    if opcoes is None:
        ativo.buscas = aquecimento_busca.planejar(resposta.get("listas"), preparo.saida, len(escolhidos), _sorteio())
    _ativos[perfil_id] = ativo
    _ultimos.pop(perfil_id, None)
    _notas.pop(perfil_id, None)
    try:
        ativo.frente = await aquecimento_janela.guardar_frente()
        rodando = await _abrir(perfil)
        rodando.aberta_por_automacao = True
        ativo.aplicativo = await aquecimento_janela.aplicativo_do_perfil(rodando.cdp_port)
        if ativo.aplicativo is not None:
            def ocultar_ate_abrir(_pagina=None):
                if not ativo.janela_aberta:
                    ativo.aplicativo.hide()

            ocultar_ate_abrir()
            rodando.context.on("page", ocultar_ate_abrir)
        await aquecimento_janela.devolver_frente(ativo.frente)
    except BaseException:
        _ativos.pop(perfil_id, None)
        raise
    ativo.tarefa = asyncio.ensure_future(_rodar(ativo, rodando, escolhidos, reservas))
    return estado(perfil_id)


async def _rodar(ativo: Aquecimento, rodando, escolhidos: list[str], reservas: list[str]) -> None:
    aba = None
    assumiu = False
    resultado = {"contou": False, "mensagem": "O aquecimento foi interrompido e não contou."}
    try:
        if ativo.email and ativo.email.contas:
            ativo.fase = "login_email"
            await aquecimento_email.entrar(rodando.context, ativo.email, ativo.parar,
                                          mostrar=ativo.aplicativo is None or ativo.janela_aberta)
        ativo.fase = "aquecendo"
        aba = ativo.aba = await aquecimento_aba.abrir_aba(rodando.context, ativo.mao)
        await aquecimento_janela.devolver_frente(ativo.frente)
        await _roteiro(ativo, aba, escolhidos, reservas)
        await _liberar(ativo)
        resultado = aquecimento_busca.com_avisos(_resultado(ativo), ativo.avisos)
    except aquecimento_email.LoginInterrompido as erro:
        resultado = {"contou": False, "mensagem": str(erro)}
    except aquecimento_mao.UsoNormal:
        assumiu = True
        rodando.aberta_por_automacao = False
        resultado = {"contou": False, "mensagem": aquecimento_mao.USADO_A_MAO, "usado_a_mao": True}
    except aquecimento_mao.JanelaFechada:
        resultado = {"contou": False, "mensagem": aquecimento_mao.JANELA_FECHADA, "janela_fechada": True}
    except Exception as erro:  # noqa: BLE001
        if ativo.mao.fechada:
            resultado = {"contou": False, "mensagem": aquecimento_mao.JANELA_FECHADA, "janela_fechada": True}
        else:
            logger.warning("Aquecimento do perfil %s interrompido: %s", ativo.perfil_id, erro)
    finally:
        ativo.fase = "enviando"
        if aba is not None:
            if assumiu:
                aba.soltar()
            else:
                await aba.fechar()
        if resultado["contou"]:
            try:
                aquecimento_marca.registrar(ativo.perfil_id, ativo.visitas)
            except OSError as erro:
                logger.error("Aquecimento do perfil %s: não gravei a marca: %s", ativo.perfil_id, erro)
                resultado = {"contou": False, "mensagem": "Não consegui gravar a marca do aquecimento."}
        try:
            if not assumiu:
                await browser_mgr.stop(ativo.perfil_id)
        finally:
            _ultimos[ativo.perfil_id] = resultado
            _notas[ativo.perfil_id] = ativo.notas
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


def _agora(ativo: Aquecimento) -> float:
    return _relogio() - ativo.mao.tempo_pausado()


async def _liberar(ativo: Aquecimento) -> None:
    mao = ativo.mao
    while not ativo.parar.is_set():
        if mao.fechada:
            raise aquecimento_mao.JanelaFechada()
        situacao = mao.avaliar()
        if situacao == aquecimento_mao.ASSUMIDA:
            raise aquecimento_mao.UsoNormal()
        if situacao == aquecimento_mao.LIVRE:
            if mao.retomada() and ativo.aba is not None and (ativo.aplicativo is None or ativo.janela_aberta):
                await ativo.aba.trazer_para_frente()
            return
        await _esperar(PASSO_MAXIMO)


async def _pausa(ativo: Aquecimento, segundos: float) -> None:
    restante = segundos
    while restante > 0 and not ativo.parar.is_set():
        await _liberar(ativo)
        passo = min(restante, PASSO_MAXIMO)
        await _esperar(passo)
        restante -= passo


async def _ler_pagina(ativo: Aquecimento, aba, segundos: float, sorteio: random.Random, destino: str = "") -> None:
    fim = _agora(ativo) + segundos
    await _liberar(ativo)
    await aba.aceitar_avisos()
    if ativo.opcoes and ativo.opcoes.usar_email and ativo.email and destino and not ativo.parar.is_set():
        await aquecimento_email.preencher(aba.pagina, ativo.email.contato, destino)
    while fim - _agora(ativo) > MARGEM_EM_SEGUNDOS and not ativo.parar.is_set():
        await _liberar(ativo)
        await aba.rolar(sorteio.randint(150, 700))
        await _pausa(ativo, min(sorteio.uniform(1.0, 4.0), max(fim - _agora(ativo), 0)))


async def _visitar(ativo: Aquecimento, aba, url: str, orcamento: float, sorteio: random.Random) -> bool:
    await _liberar(ativo)
    chegou = await aba.ir(url)
    if chegou is None:
        return False
    await _paginas(ativo, aba, chegou, orcamento, sorteio, destino=url)
    return True


async def _paginas(ativo: Aquecimento, aba, chegou: str, orcamento: float, sorteio: random.Random, destino: str = "") -> None:
    ativo.visitas.append(chegou)
    paginas = ativo.opcoes.profundidade if ativo.opcoes else sorteio.randint(*PAGINAS_POR_SITE)
    for numero in range(paginas):
        await _ler_pagina(ativo, aba, orcamento / paginas, sorteio, destino)
        if numero == paginas - 1 or ativo.parar.is_set():
            break
        links = await aba.links_do_site()
        if not links:
            break
        alvo = sorteio.choice(links)
        await _liberar(ativo)
        seguiu = await aba.clicar_em(alvo) if sorteio.random() < 0.5 else await aba.ir(alvo)
        if seguiu is None:
            break
        ativo.visitas.append(seguiu)


async def _roteiro(ativo: Aquecimento, aba, escolhidos: list[str], reservas: list[str]) -> None:
    sorteio = _sorteio()
    fila, reservas = list(escolhidos), list(reservas)
    inicio = _agora(ativo)
    sites_feitos = 0
    while fila and not ativo.parar.is_set():
        await _liberar(ativo)
        ativo.site = sites_feitos + 1
        restante = max(DURACAO_EM_SEGUNDOS - (_agora(ativo) - inicio), 0)
        if ativo.opcoes:
            orcamento = ativo.opcoes.segundos_por_url * ativo.opcoes.profundidade
        else:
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
