from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend import execucoes_agente as diario, loja_publicacao as publicar
from backend.loja_infoprodutos import ErroLoja


def test_tema_nao_persistido_exige_revisao():
    shop = Mock()
    shop.consulta.side_effect = [{'role': 'UNPUBLISHED'}, {'theme': {'role': 'MAIN'}}, {'role': 'UNPUBLISHED'}]
    with pytest.raises(ErroLoja, match='principal'):
        publicar.publicar_tema(shop, 'tema')
    assert [c.args[1] for c in shop.consulta.call_args_list] == ['theme', 'themePublish', 'theme']


def test_diario_interrompe_no_primeiro_resultado_incerto(tmp_db, monkeypatch):
    perfil = str(uuid4())
    monkeypatch.setattr(publicar.loja_publicar_politicas, 'publicar', Mock())
    produtos = Mock(side_effect=ErroLoja('resultado incerto'))
    monkeypatch.setattr(publicar, 'publicar_produtos', produtos)
    tema = Mock()
    monkeypatch.setattr(publicar, 'publicar_tema', tema)
    args = perfil, Mock(), tmp_db, {}, {}, {}, 'tema', Mock()
    with pytest.raises(ErroLoja):
        publicar.executar(*args)
    tema.assert_not_called()
    parcial, = diario.recentes(perfil)
    assert parcial['estado'] == 'nao_confirmado' and parcial['progresso'] == 33
    assert parcial['ultima'] == 'politicas' and parcial['proxima'] == 'produtos'
    produtos.side_effect = None
    publicar.executar(*args)
    final, anterior = diario.recentes(perfil)
    assert final['estado'] == 'concluido' and final['progresso'] == 100
    assert anterior == parcial and final['execucao'] != parcial['execucao']
    tema.assert_called_once()


def test_produto_alterado_entre_validacao_e_envio():
    canal = {'id': 'loja', 'channels': {'nodes': [{'handle': 'online-store'}]}}
    item = {'handle': 'a', 'titulo': 'Guia', 'variantes': [{'sku': 'A'}]}
    produto = {'id': '1', 'vendor': 'Marca', 'status': 'DRAFT', 'publishedOnPublication': False,
               'variants': {'nodes': [{'sku': 'A', 'inventoryItem': {'requiresShipping': False}}]}}
    shop = Mock()
    shop.consulta.side_effect = [{'nodes': [canal], 'pageInfo': {'hasNextPage': False}}, produto, dict(produto, id='2')]
    with pytest.raises(ErroLoja, match='rascunho'):
        publicar.publicar_produtos(shop, {'marca': 'Marca', 'produtos': [item]}, Mock())
    assert all('mutation' not in c.args[0] for c in shop.consulta.call_args_list)
