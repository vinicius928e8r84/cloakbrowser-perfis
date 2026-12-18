from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from backend.loja_infoprodutos import ErroLoja
from backend.loja_shopify import LojaShopify
from backend.loja_publicacao import publicar_produtos, publicar_tema


def test_publicacao_retomavel_no_canal_correto():
    canal = {'id': 'loja', 'channels': {'nodes': [{'handle': 'online-store', 'name': 'Loja virtual'}]}}
    produto = {'id': '1', 'vendor': 'Marca', 'status': 'DRAFT', 'publishedOnPublication': False,
               'variants': {'nodes': [{'sku': 'A', 'inventoryItem': {'requiresShipping': False}}]}}
    catalogo = {'marca': 'Marca', 'produtos': [{'handle': 'a', 'titulo': 'A', 'variantes': [{'sku': 'A'}]}]}
    respostas = {'publications': {'nodes': [canal], 'pageInfo': {'hasNextPage': False}},
                 'productByIdentifier': produto, 'productUpdate': {'product': {'status': 'ACTIVE'}},
                 'publishablePublish': {'publishable': {'publishedOnPublication': True}},
                 'theme': {'role': 'UNPUBLISHED'}, 'themePublish': {'theme': {'role': 'MAIN'}}}
    shop = Mock()
    def consultar(query, campo, variaveis=None):
        if campo == 'productUpdate':
            produto.update(status='ACTIVE')
        elif campo == 'publishablePublish':
            produto.update(publishedOnPublication=True)
        elif campo == 'themePublish':
            respostas['theme']['role'] = 'MAIN'
        return respostas[campo]

    shop.consulta.side_effect = consultar
    publicar_produtos(shop, catalogo, Mock())
    assert shop.consulta.call_args_list[-2].args[2] == {'id': '1', 'canal': 'loja'}
    publicar_tema(shop, 'tema')
    assert [c.args[1] for c in shop.consulta.call_args_list] == [
        'publications', 'productByIdentifier', 'productByIdentifier', 'productUpdate', 'productByIdentifier',
        'publishablePublish', 'productByIdentifier', 'theme', 'themePublish', 'theme']
    produto.update(status='ACTIVE', publishedOnPublication=True)
    respostas['theme']['role'] = 'MAIN'
    shop.reset_mock()
    publicar_produtos(shop, catalogo, Mock())
    publicar_tema(shop, 'tema')
    assert all('mutation' not in c.args[0] for c in shop.consulta.call_args_list)
    produto['vendor'] = 'Outra'
    with pytest.raises(ErroLoja, match='rascunho'):
        publicar_produtos(shop, catalogo, Mock())


def test_acesso_ao_tema_e_diagnostico_sem_segredos():
    app = SimpleNamespace(domain='teste.myshopify.com')
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(403, text='segredo'))) as client:
        shop = LojaShopify(client, app, token='segredo')
        with pytest.raises(ErroLoja, match='themes: Acesso negado .*403') as erro:
            shop.consulta('{themes{nodes{id}}}', 'themes')
        assert 'segredo' not in str(erro.value)
        shop.consulta = Mock(return_value={'accessScopes': [{'handle': 'write_products'}]})
        with pytest.raises(ErroLoja, match='write_themes'):
            shop.permissoes()
