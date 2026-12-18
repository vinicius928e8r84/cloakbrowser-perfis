import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from backend import main, profile_routes, sessao_agente
from backend.controle_agente import Controle
from backend.verificacao_agente import conferir


def aba(foco=True):
    return SimpleNamespace(url='https://loja.test/conta?privado=1', is_closed=lambda: False,
        screenshot=AsyncMock(return_value=b'jpeg'), bring_to_front=AsyncMock(),
        evaluate=AsyncMock(side_effect=lambda expr: foco if 'Focus' in expr else [1000, 600]),
        mouse=SimpleNamespace(click=AsyncMock()))


@pytest.fixture
def sessao(monkeypatch):
    s = SimpleNamespace(profile_id='p', context=SimpleNamespace(pages=[aba()]), agente_interno=True,
                        controle=Controle(), clientes_cdp=0)
    monkeypatch.setattr(main.browser_mgr, 'running', {'p': s})
    monkeypatch.setattr(sessao_agente, 'obter', lambda pid, usuario: (s, usuario or 'titular'))
    monkeypatch.setattr(profile_routes.db, 'get_profile', lambda pid: {'id': pid, 'archived_at': None})
    return s


async def quadro():
    resposta = await sessao_agente.acompanhar('p', None)
    assert resposta.headers['cache-control'] == 'no-store'
    assert 'privado' not in resposta.headers['x-sessao']
    return json.loads(resposta.headers['x-sessao'])


async def enviar(q, tipo, usuario=None, **campos):
    entrada = sessao_agente.Entrada(aba=q['aba'], revisao=q['revisao'], tipo=tipo, **campos)
    return await sessao_agente.acompanhar('p', usuario, entrada)


@pytest.mark.asyncio
async def test_interacao_e_transferencia(sessao, monkeypatch):
    gerente = main.browser_mgr
    pagina = sessao.context.pages[0]
    q = await quadro()
    await enviar(q, 'clique', x=.5, y=.25)
    pagina.mouse.click.assert_awaited_once_with(500, 150, button='left')
    assert main._sessao_cdp('p') is None
    with pytest.raises(HTTPException):
        await enviar(q, 'clique')
    pagina.mouse.click.assert_awaited_once()

    async def parar(pid, expected):
        assert pid in gerente._transferindo
        assert gerente.running.pop(pid) is expected is sessao
        sessao.context.pages.clear()

    async def abrir(profile, agente, manual):
        assert not gerente.running and not agente and manual
        gerente.running['p'] = SimpleNamespace(controle_manual=True, ws_port=None, display=None)
        return gerente.running['p']

    monkeypatch.setattr(gerente, 'stop', parar)
    monkeypatch.setattr(gerente, 'launch', abrir)
    resultado = await profile_routes.launch_profile('p', None, 'assumir')
    assert resultado.cdp_url is None and main._sessao_cdp('p') is None
    assert 'p' not in gerente._transferindo


@pytest.mark.asyncio
async def test_pagina_mudou_na_mesma_aba(sessao):
    q = await quadro()
    pagina = sessao.context.pages[0]
    pagina.url = 'https://loja.test/outra'
    with pytest.raises(HTTPException) as erro:
        await enviar(q, 'clique')
    assert erro.value.status_code == 409
    pagina.mouse.click.assert_not_awaited()


@pytest.mark.asyncio
async def test_abas_operadores_e_retomada(sessao):
    outra = aba(False)
    sessao.context.pages.append(outra)
    q = await quadro()
    destino = q['abas'][1]['id']
    manual = await enviar(q, 'selecionar', destino=destino)
    outra.bring_to_front.assert_awaited_once()
    assert manual['aba'] == destino and manual['modo'] == 'manual'
    with pytest.raises(HTTPException):
        await enviar(manual, 'retomar', 'outra pessoa')
    await enviar(manual, 'direito')
    outra.mouse.click.assert_awaited_once_with(0, 0, button='right')
    sessao.context.pages.pop()
    with pytest.raises(HTTPException):
        await enviar(manual, 'clique')
    antigo = sessao.controle.interromper
    await enviar(await quadro(), 'retomar')
    assert antigo.is_set() and not sessao.controle.interromper.is_set()
    assert main._sessao_cdp('p') is sessao


@pytest.mark.asyncio
async def test_perda_de_presenca_nao_libera_agente(sessao, monkeypatch):
    instante = 100
    monkeypatch.setattr('backend.controle_agente.monotonic', lambda: instante)
    manual = await enviar(await quadro(), 'pausar')
    instante += 50
    await quadro()
    instante += 50
    assert (await quadro())['modo'] == 'manual'
    instante += 60
    with pytest.raises(HTTPException):
        await enviar(manual, 'retomar')
    espera = await quadro()
    assert espera['modo'] == 'aguardando' and espera['revisao'] != manual['revisao']
    assert sessao.controle.interromper.is_set() and main._sessao_cdp('p') is None
    with pytest.raises(HTTPException):
        await enviar(espera, 'retomar')
    assumido = await enviar(espera, 'pausar', 'outra pessoa')
    assert assumido['modo'] == 'manual'
    assert (await enviar(assumido, 'retomar', 'outra pessoa'))['modo'] == 'agente'


@pytest.mark.asyncio
async def test_pausa_desconecta_sem_repetir_comandos(sessao, monkeypatch):
    import websockets
    conexao = MagicMock()
    inicio = asyncio.Event()
    async def receber():
        inicio.set()
        await asyncio.Event().wait()
    async def aguardar():
        await asyncio.Event().wait()
        yield 'mensagem'
    servidor = conexao.__aenter__.return_value
    servidor.__aiter__ = lambda _: aguardar()
    monkeypatch.setattr(websockets, 'connect', lambda *args, **kwargs: conexao)
    cliente = SimpleNamespace(receive=receber, close=AsyncMock())
    tarefa = asyncio.create_task(main._proxy_cdp_websocket(cliente, 'simulado', 'teste', sessao))
    await asyncio.wait_for(inicio.wait(), 2)
    assert sessao.clientes_cdp == 1
    await enviar(await quadro(), 'clique')
    await asyncio.wait_for(tarefa, 2)
    cliente.close.assert_awaited_once()
    assert sessao.clientes_cdp == 0
    sessao.context.pages[0].mouse.click.assert_awaited_once()


@pytest.mark.asyncio
async def test_ambiguidade_pede_titular_e_isola_perfis(sessao):
    outro = Controle()
    pagina = sessao.context.pages[0]
    alvo = MagicMock(count=AsyncMock(return_value=2), is_visible=AsyncMock(return_value=True))
    pagina.get_by_role = MagicMock(return_value=alvo)
    resultado = await enviar(await quadro(), 'conferir', site='https://loja.test', rotulo='Produtos')
    assert resultado['resultado'] == 'ambiguo' and resultado['modo'] == 'aguardando'
    assert not outro.interromper.is_set() and outro.modo == 'agente'
    alvo.count.return_value = 1
    assert await conferir(pagina, 'https://loja.test', 'Produtos', 'heading') == 'visivel'
    assert await conferir(pagina, 'https://outra.test', 'Produtos', 'heading') == 'origem_divergente'
    pagina.mouse.click.assert_not_awaited()
