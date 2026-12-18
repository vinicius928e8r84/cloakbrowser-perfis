import json
from zipfile import ZipFile

import pytest

from backend import loja_infoprodutos as info
from backend import loja_tema_info as tema
from backend.informacoes_usuario_routes import StoreInfo
from backend.tests.test_loja_geracao import plano_teste


def exemplo(pasta, marca, cor):
    plano = info.Plano.model_validate(plano_teste())
    plano.marca.generated_brand = marca
    plano.marca.primary_color = cor
    loja = StoreInfo()
    itens = info.catalogo(plano, loja, info.especificar(loja), 'serie')
    for nome in ('logo.jpg', 'hero.png', 'hero-mobile.webp', 'faixa.png', 'colecao.png'):
        info.gravar(pasta / 'LOJA/MARCA' / nome, marca.encode())
    dados = {'contact_email': marca + '@example.invalid', 'contact_phone': '555-0100', 'legal_name': 'NAO_EXPORTAR'}
    return plano, itens, dados


def test_identidade_e_catalogo_independentes(tmp_path):
    for nome, cor, contraste in [('Aquarela', '#143321', '#FFFFFF'), ('Ritmo', '#FFEEDD', '#000000')]:
        pasta = tmp_path / nome
        plano, itens, contatos = exemplo(pasta, nome, cor)
        arquivo = tema.pacote_vitrine(pasta, plano, itens, contatos)
        with ZipFile(arquivo) as z:
            assert z.testzip() is None
            assert 'templates/index.liquid' not in z.namelist()
            assert 'assets/style.css' not in z.namelist()
            assert z.read('assets/logo.jpg') == nome.encode()
            assert b'logo.jpg' in z.read('sections/header.liquid')
            assert b'hero-mobile.webp' in z.read('sections/hero.liquid')
            assert b'NAO_EXPORTAR' not in b''.join(z.read(f) for f in z.namelist())
            cfg = json.loads(z.read('config/settings_data.json'))['current']
            assert cfg['brand'] == nome and cfg['primary'] == cor and cfg['on_primary'] == contraste
            assert cfg['email'] == contatos['contact_email'] and cfg['phone'] == contatos['contact_phone']
            schema = json.loads(z.read('config/settings_schema.json'))
            assert next(s['default'] for g in schema for s in g['settings'] if s['id'] == 'hours') == 'Monday – Friday: 8:30 AM – 5:00 PM'
            inicio = json.loads(z.read('templates/index.json'))
            assert inicio['order'] == ['hero', 'values', 'grupo0', 'collection_banner', 'grupo1', 'brand_banner', 'faq', 'about']
            secoes = inicio['sections']
            assert secoes['grupo0']['settings']['items'] == [p['handle'] for p in itens[:5]]
            assert secoes['grupo1']['settings']['items'] == [p['handle'] for p in itens[5:]]
            assert secoes['faq']['blocks']['q0']['settings']['title'] == plano.faq[0].pergunta
            assert b'name="checkout"' in z.read('sections/main-cart.liquid')
            assert b'group.products' in z.read('sections/featured.liquid')
        antes = arquivo.read_bytes()
        assert tema.pacote_vitrine(pasta, plano, itens, {}).read_bytes() == antes


def test_categorias_da_loja(tmp_path):
    plano, itens, _ = exemplo(tmp_path, 'Estudo', '#112233')
    itens[0]['tipo'] = 'Técnicas de desenho'
    inicio = tema._inicio(plano, itens[:1])
    assert inicio['sections']['grupo0']['settings']['group'] == 'tecnicas-de-desenho'
    assert 'grupo1' not in inicio['order']
    vinte = [dict(itens[0], tipo=str(i)) for i in range(20)]
    assert len(tema._inicio(plano, vinte)['order']) == 25


def test_ausencia_de_arte_nao_usa_outra_marca(tmp_path):
    plano, itens, contatos = exemplo(tmp_path, 'Estudo', '#112233')
    with pytest.raises(info.ErroLoja, match='logo'):
        tema.pacote_vitrine(tmp_path / 'outra', plano, itens, contatos)
