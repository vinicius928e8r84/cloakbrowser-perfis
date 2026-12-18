from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from backend import fila_laboratorio as lab
from backend.fila_laboratorio import Fila


def test_fila_recupera_sem_repetir_ou_misturar_perfis(tmp_path):
    arquivo = tmp_path / 'laboratorio.sqlite'
    fila = Fila(arquivo)
    for chave, perfil in [('a', 1), ('b', 1), ('c', 2), ('d', 3)]:
        fila.incluir('teste', chave, perfil)
        fila.incluir('teste', chave, perfil)
    fila.ciclo()
    fila.ciclo()
    a, b, c, d = fila.listar('teste')
    assert [a['passo'], b['passo'], c['passo'], d['passo']] == [1, 0, 1, 0]
    fila.comando('teste', 'a', a['revisao'], 'pausar')
    with pytest.raises(ValueError):
        fila.comando('teste', 'a', a['revisao'], 'continuar')
    fila.ciclo()
    fila = Fila(arquivo)
    fila.recuperar()
    a, b, c, d = fila.listar('teste')
    assert [a['estado'], b['estado'], c['estado'], d['estado']] == ['pausada', 'fila', 'revisar', 'revisar']
    assert fila.listar('outra') == []
    with pytest.raises(ValueError):
        fila.comando('outra', 'c', c['revisao'], 'continuar')
    fila.comando('teste', 'd', d['revisao'], 'cancelar')
    for t in (a, c):
        fila.comando('teste', t['id'], t['revisao'], 'continuar')
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda _: fila.ciclo(), range(30)))
    assert [t['passo'] for t in fila.listar('teste')] == [10, 10, 10, 0]
    with fila.transacao() as db:
        assert db.execute('SELECT COUNT(*) FROM provas').fetchone()[0] == 30


def test_recusa_prova_divergente(tmp_path):
    fila = Fila(tmp_path / 'laboratorio.sqlite')
    fila.incluir('teste', 'id', 1)
    fila.ciclo()
    fila.ciclo()
    with fila.transacao() as db:
        db.execute('UPDATE provas SET perfil=2')
    fila.ciclo()
    tarefa, = fila.listar('teste')
    assert tarefa['estado'] == 'revisar' and tarefa['passo'] == 1
    with pytest.raises(ValueError, match='divergente'):
        fila.comando('teste', 'id', tarefa['revisao'], 'continuar')


def test_rascunho_nao_dispara_execucao(app_client, tmp_path, monkeypatch):
    fila = Fila(tmp_path / 'laboratorio.sqlite')
    monkeypatch.setattr(lab, 'acesso', lambda _: (fila, 'teste'))
    rota = '/api/laboratorio/objetivo'
    dados = dict(objetivo='Contar itens', resultado='Total validado', limites='Somente leitura', revisao=0)
    assert app_client.get(rota).json() is None
    assert app_client.put(rota, json={**dados, 'objetivo': ' '}).status_code == 422
    assert app_client.put(rota, json=dados).json()['revisao'] == 1
    assert app_client.put(rota, json=dados).status_code == 409
    assert app_client.get(rota).json() == {**dados, 'revisao': 1}
    assert fila.listar('teste') == []


def test_sem_laboratorio_nao_expoe_fila(app_client):
    rota = '/api/laboratorio/fila'
    assert app_client.get(rota).status_code == 404
    assert app_client.post(rota, json={'acao': 'incluir', 'id': str(uuid4())}).status_code == 404
