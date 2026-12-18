from unittest.mock import Mock

import pytest

from backend import loja_publicar_politicas as pol
from backend.loja_campos_politicas import limpar, para_modelo
from backend.loja_infoprodutos import ErroLoja
from backend.loja_shopify import LojaShopify


def test_campos_ausentes_nao_deixam_rotulos_variaveis_ou_valores_inventados():
    dados = {'legal_name': 'Editora', 'contact_email': 'help@example.com'}
    modelo = para_modelo(dados)
    texto = f'''<ul>
<li>Empresa: Editora ({modelo['business_type']})</li>
<li>Telefone: {modelo['contact_phone']}</li>
<li>Endereço: {modelo['business']['address']}</li>
<li>Site: {modelo['domain']}</li>
<li>E-mail: help@example.com</li>
</ul>
<h2>Prazo</h2>
<p>Prazo: {modelo['entrega_digital']['prazo']}</p>
<h2>Outros dados</h2>
<p>Registro: {{{{REGISTRO}}}}</p>'''
    assert limpar(texto, dados).strip() == '<ul>\n<li>Empresa: Editora</li>\n<li>E-mail: help@example.com</li>\n</ul>'
    assert limpar('## Telefone\n\n- Telefone: {{TELEFONE}}\n\n## Loja\n\nEditora', dados) == '## Loja\n\nEditora'
    assert dados == {'legal_name': 'Editora', 'contact_email': 'help@example.com'}


@pytest.fixture
def publicar(tmp_path, monkeypatch):
    empresa = dict(legal_name='Editora', business_type='LLC', public_address='10 Pine St, Chicago IL, US',
                   contact_phone='5550100', domain='nomedamarca.com', contact_email='help@nomedamarca.com', delivery_hours='24')
    for codigo in ('US', 'UK'):
        pasta = tmp_path / 'LOJA' / 'POLITICAS' / codigo / 'SHOPIFY'
        pasta.mkdir(parents=True)
        for tipo in pol.TIPOS:
            (pasta / f'{tipo}.html').write_text(f'<p>{codigo} {tipo}</p>')
    monkeypatch.setattr(pol, 'validar', Mock())
    shop = Mock()
    salvas = []
    def consultar(q, campo, dados=None):
        if campo == 'shop':
            return {'shopPolicies': list(salvas)}
        salvas.append(dados['input'])
        return {'shopPolicy': {'type': dados['input']['type']}}
    shop.consulta.side_effect = consultar

    def executar(mercado):
        pol.publicar(shop, tmp_path, {'market': mercado, 'currency': 'USD'}, empresa, {'marca': 'Acme'}, Mock())
    return executar, shop


@pytest.mark.parametrize('mercado,codigo', [('GB', 'UK'), ('UK', 'UK'), ('US', 'US')])
def test_envia_quatro_politicas_sem_tocar_na_privacidade(publicar, mercado, codigo, tmp_path):
    executar, shop = publicar
    if mercado == 'US':
        (tmp_path / 'LOJA/POLITICAS/US/SHOPIFY/PRIVACY_POLICY.html').write_text('{{arquivo antigo}}')
    executar(mercado)
    assert shop.consulta.call_count == 12
    gravacoes = [c for c in shop.consulta.call_args_list if c.args[1] == 'shopPolicyUpdate']
    assert len(gravacoes) == 4
    assert set(pol.validar.call_args.args[0]) == {'SHIPPING_POLICY', 'REFUND_POLICY', 'TERMS_OF_SERVICE', 'CONTACT_INFORMATION'}
    assert pol.validar.call_args.args[1]['privacy_automatica'] is True
    for chamada, tipo in zip(gravacoes, pol.TIPOS):
        assert chamada.args[1:] == ('shopPolicyUpdate', {'input': {'type': tipo, 'body': f'<p>{codigo} {tipo}</p>'}})
    assert pol.validar.call_args.args[1]['contact_email'] == 'help@acme.com'


@pytest.mark.parametrize('mercado', ['US,GB', 'BR', 'US,DE', ''])
def test_nao_publica_modelo_de_referencia(publicar, mercado):
    executar, shop = publicar
    with pytest.raises(ErroLoja, match='mercado'):
        executar(mercado)
    shop.consulta.assert_not_called()


def test_verifica_tudo_antes_da_primeira_mutacao(publicar, tmp_path):
    executar, shop = publicar
    (tmp_path / 'LOJA/POLITICAS/UK/SHOPIFY/CONTACT_INFORMATION.html').unlink()
    with pytest.raises(ErroLoja, match='contato'):
        executar('GB')
    pol.validar.side_effect = ErroLoja('Reprovada')
    with pytest.raises(ErroLoja, match='Reprovada'):
        executar('US')
    shop.consulta.assert_not_called()


def test_exige_confirmacao_da_shopify(publicar):
    executar, shop = publicar
    shop.consulta.side_effect = [None]
    with pytest.raises(ErroLoja, match='não confirmou'):
        executar('US')
    shop.consulta.assert_called_once()


def test_politica_nao_repete_gravacao_e_preserva_edicao_manual(publicar):
    executar, shop = publicar
    executar('US')
    shop.reset_mock()
    executar('US')
    assert all(c.args[1] == 'shop' for c in shop.consulta.call_args_list)
    with pytest.raises(ErroLoja, match='outra política'):
        executar('GB')
    assert all(c.args[1] == 'shop' for c in shop.consulta.call_args_list)


def test_permissao_extra_so_para_publicar():
    shop = Mock()
    shop.consulta.return_value = {'accessScopes': [{'handle': nome} for nome in (
        'write_products', 'write_files', 'write_publications', 'write_themes')]}
    LojaShopify.permissoes(shop)
    with pytest.raises(ErroLoja, match='write_legal_policies'):
        LojaShopify.permissoes(shop, publicar=True)
