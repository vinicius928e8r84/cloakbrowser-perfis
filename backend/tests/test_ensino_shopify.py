from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from backend import ensino_shopify as ensino, guia_shopify as guia


def test_gravacoes_separadas_por_perfil_e_etapa(app_client, monkeypatch):
    c = app_client
    def criar(nome):
        perfil = c.post('/api/profiles', json={'name': nome}).json()['id']
        return f'/api/profiles/{perfil}/shopify'

    base = criar('A')
    rota = base + '/ensino/moeda'
    salvar = {'acao': 'salvar', 'revisao': 0, 'passos': ['Geral', 'Moeda', 'Salvar']}
    assert c.post(rota, json={**salvar, 'passos': ['conteúdo arbitrário']}).status_code == 422
    assert c.post(base + '/ensino/2fa', json=salvar).status_code == 422
    assert c.post(rota, json=salvar).json()['revisao'] == 1
    assert c.post(rota, json=salvar).status_code == 409
    assert c.get(rota).json()['passos'] == salvar['passos']
    assert not c.get(criar('B') + '/ensino/moeda').json()['passos']
    assert not c.get(base + '/ensino/idioma').json()['passos']
    responder = Mock(return_value='Confira os passos.')
    monkeypatch.setattr(guia, '_modelo', lambda: ('openai', 'teste', 'teste'))
    monkeypatch.setattr(guia.gostos_ia, 'responder', responder)
    assert c.post(base + '/guia', json={'acao': 'orientar', 'etapa': 'moeda'}).is_success
    assert 'demonstracao_do_titular' in responder.call_args.args[4][0]['content']
    assert c.post(rota, json={'acao': 'apagar', 'revisao': 1}).json()['passos'] == []
    assert not c.get(rota).json()['passos']
    assert c.get(base.removesuffix('/shopify') + '/processos').json() == {}


def test_captura_exclusiva_e_limitada_ao_admin(app_client, monkeypatch):
    c = app_client
    perfil = c.post('/api/profiles', json={'name': 'Teste'}).json()['id']
    base = f'/api/profiles/{perfil}/shopify/ensino/'
    pagina = SimpleNamespace(url='https://example.test/', evaluate=AsyncMock(return_value=[]))
    sessao = SimpleNamespace(agente_interno=False, context=SimpleNamespace(pages=[pagina]))
    monkeypatch.setattr(ensino.browser_mgr, 'running', {perfil: sessao})
    monkeypatch.setattr(ensino, 'PAGINAS', {})
    def enviar(acao, etapa='idioma'):
        return c.post(base + etapa, json={'acao': acao, 'revisao': 0})

    assert enviar('gravar').status_code == 409
    pagina.evaluate.assert_not_called()
    pagina.url = 'https://admin.shopify.com/store/demo/settings'
    assert enviar('gravar').is_success
    assert enviar('gravar', 'moeda').status_code == 409
    pagina.evaluate.return_value = ['Idiomas', 'não permitido', 'Salvar']
    assert enviar('parar').json()['passos'] == ['Idiomas', 'Salvar']
    assert enviar('ler').status_code == 409
    assert enviar('gravar').is_success
    pagina.url = 'https://admin.shopify.com/store/outra/settings'
    assert enviar('ler').status_code == 409
