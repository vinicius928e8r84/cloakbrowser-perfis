import asyncio
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend import execucoes_agente as diario, sessao_agente as api
from backend.controle_agente import Controle


@pytest.mark.asyncio
@pytest.mark.parametrize('quantidade,resultado', [(0, 'ausente'), (1, 'nao_confirmado')])
async def test_sem_prova_interrompe_antes_de_continuar(monkeypatch, quantidade, resultado):
    pagina = SimpleNamespace(url='https://demo.test/', evaluate=AsyncMock(return_value=True),
                             is_closed=lambda: False, get_by_role=MagicMock())
    pagina.get_by_role.return_value = SimpleNamespace(count=AsyncMock(return_value=quantidade),
                                                    is_visible=AsyncMock(return_value=False))
    c = Controle()
    sessao = SimpleNamespace(context=SimpleNamespace(pages=[pagina]), controle=c, clientes_cdp=0)
    monkeypatch.setattr(api.browser_mgr, 'running', {'demo': sessao})
    monkeypatch.setattr(api, 'obter', lambda *_: (sessao, 'teste'))
    aba = await api.aba_atual(c, [pagina])
    c.observar(aba)
    pedido = api.Entrada(aba=aba, revisao=c.revisao, tipo='conferir', site=pagina.url, rotulo='Salvo')
    resposta = await api.acompanhar('demo', None, pedido)
    assert resposta['resultado'] == resultado
    assert resposta['modo'] == 'aguardando'
    assert c.interromper.is_set()


def test_retomada_exige_conferencia_e_separa_tentativas(app_client):
    c = app_client
    def criar():
        perfil = c.post('/api/profiles', json={'name': str(uuid4())}).json()['id']
        return f'/api/profiles/{perfil}/execucoes'

    base = criar()
    rota = f'{base}/{uuid4()}'
    dados = {'versao': 1, 'etapas': ['moeda', 'idioma'], 'revisao': 0}
    assert c.put(rota, json=dados).json()['progresso'] == 0
    assert c.put(f'{base}/{uuid4()}', json=dados).is_success
    assert c.get(criar()).json() == []
    dados.update(etapa='moeda', estado='em_andamento', revisao=1)
    assert c.put(rota, json=dados).is_success
    dados.update(estado='nao_confirmado', revisao=2)
    assert c.put(rota, json=dados).is_success
    relido = c.get(rota).json()
    perfil, execucao = rota.split('/')[3::2]
    leitor = ('import json,sys; from backend import execucoes_agente as d; '
              'sys.stdout.write(json.dumps(d.consultar(*sys.argv[1:])))')
    reinicio = subprocess.check_output(
        [sys.executable, '-c', leitor, perfil, execucao],
        env={**os.environ, 'CLOAKBROWSER_MANAGER_DATA_DIR': str(diario.database.DATA_DIR)}, timeout=15,
    )
    assert json.loads(reinicio) == relido
    assert relido['proxima'] == 'moeda' and relido['progresso'] == 0
    dados.update(estado='confirmado', revisao=relido['revisao'])
    assert c.put(rota, json=dados).status_code == 409
    dados.update(estado='reconferindo')
    assert c.put(rota, json=dados).is_success
    dados.update(estado='confirmado', revisao=4)
    assert c.put(rota, json=dados).json()['progresso'] == 50
    assert c.put(rota, json=dados).status_code == 409
    recente, anterior = c.get(base).json()
    assert recente['execucao'] == rota.split('/')[-1]
    assert recente['proxima'] == 'idioma' and recente['ultima'] == 'moeda'
    assert anterior['progresso'] == 0
    dados.update(etapa='idioma', estado='em_andamento', revisao=5)
    assert c.put(rota, json={**dados, 'versao': 2}).status_code == 409
    assert c.put(rota, json=dados).is_success
    dados.update(estado='confirmado', revisao=6)
    assert c.put(rota, json=dados).json()['progresso'] == 100
    assert c.put(rota, json={**dados, 'revisao': 7}).status_code == 409
    assert c.get(rota).json()['confirmadas'] == ['moeda', 'idioma']


@pytest.mark.asyncio
async def test_limite_conta_aberturas_e_libera_cancelamentos(monkeypatch):
    iniciou = asyncio.Event()
    async def abrir(perfil, agente):
        iniciou.set()
        await asyncio.Event().wait()

    mgr = SimpleNamespace(runtime=SimpleNamespace(is_native=True), launch=abrir,
                          running={'a': SimpleNamespace(agente_interno=True)})
    monkeypatch.setattr(api, 'browser_mgr', mgr)
    tarefa = asyncio.create_task(api.abrir({'id': 'b'}))
    await asyncio.wait_for(iniciou.wait(), 2)
    try:
        with pytest.raises(HTTPException) as erro:
            await asyncio.wait_for(api.abrir({'id': 'c'}), 2)
        assert erro.value.status_code == 429
    finally:
        tarefa.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarefa
    mgr.launch = AsyncMock(return_value='aberto')
    assert await api.abrir({'id': 'c'}) == 'aberto'
    mgr.launch.assert_awaited_once_with({'id': 'c'}, agente=True)


def test_so_uma_transicao_concorrente_por_revisao(tmp_db):
    chave = (uuid4(), uuid4(), 1, ['tema'])
    diario.registrar(*chave, 0)
    def iniciar(_):
        try:
            return diario.registrar(*chave, 1, 'tema', 'em_andamento')['revisao']
        except ValueError:
            return 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(iniciar, range(2))) == [0, 2]
    assert diario.consultar(*chave[:2])['progresso'] == 0
