from unittest.mock import Mock

from backend import guia_shopify as guia


def test_guia_usa_cerebro_sem_enviar_perfil_ou_marcar_etapa(app_client, monkeypatch):
    c = app_client
    perfil = c.post('/api/profiles', json={'name': 'Exemplo privado'}).json()['id']
    base = f'/api/profiles/{perfil}'
    rota = base + '/shopify/guia'
    pedido = {'acao': 'orientar', 'etapa': 'moeda'}
    resposta = Mock(return_value='Confira a moeda.')
    monkeypatch.setattr(guia.gostos_ia, 'responder', resposta)
    monkeypatch.setattr(guia.modelos_da_ia, 'modelo_do_agente', lambda: None)
    assert c.post(rota, json=pedido).status_code == 409
    monkeypatch.setattr(guia.modelos_da_ia, 'modelo_do_agente', lambda: 'gpt-5.4')
    monkeypatch.setattr(guia.modelos_da_ia, 'chave_do_provedor', lambda _: None)
    assert c.post(rota, json=pedido).status_code == 409
    monkeypatch.setattr(guia.modelos_da_ia, 'chave_do_provedor', lambda _: 'teste')
    assert c.post(rota, json={**pedido, 'acao': 'conferir'}).json() == {'modelo': 'gpt-5.4'}
    assert c.post(rota, json={**pedido, 'etapa': '2fa'}).status_code == 422
    assert c.post(rota, json={**pedido, 'texto': 'privado'}).status_code == 422
    resposta.assert_not_called()
    assert c.post(rota, json=pedido).json()['orientacao'] == 'Confira a moeda.'
    assert resposta.call_args.args[1:3] == ('gpt-5.4', 'openai')
    assert resposta.call_args.args[4] == [{'role': 'user', 'content': '{"etapa": "Moeda"}'}]
    assert c.get(base + '/processos').json() == {}
    assert c.patch(base + '/processos', json={'etapa': 'moeda', 'estado': 'concluido'}).is_success
    assert c.post(rota, json=pedido).status_code == 409
    resposta.assert_called_once()
