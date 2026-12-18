import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from .loja_infoprodutos import ErroLoja, Plano, gravar, slug

BASE = Path(__file__).with_name('tema_info')


def _texto_sobre(cor):
    rgb = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lum = sum(peso * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
              for peso, v in zip((.2126, .7152, .0722), rgb))
    return '#FFFFFF' if lum < .179 else '#000000'


def _configuracao(plano, contatos):
    m, r = plano.marca, plano.rotulos
    sobre = _texto_sobre(m.primary_color)
    fundo = m.primary_color if sobre == '#FFFFFF' else m.text_color
    return {'current': {
        'brand': m.generated_brand, 'bg': m.background_color, 'text': m.text_color,
        'primary': m.primary_color, 'on_primary': sobre, 'surface': m.secondary_colors[0],
        'accent': m.accent_color, 'footer_bg': fundo, 'footer_fg': _texto_sobre(fundo),
        'email': contatos.get('contact_email', ''), 'phone': contatos.get('contact_phone', ''),
        'buy_label': r.comprar, 'cart_label': r.carrinho, 'checkout_label': r.finalizar,
        'sections': {
            'header': {'type': 'header', 'settings': {'notice': m.slogan}},
            'footer': {'type': 'footer', 'settings': {'copy': m.short_description}},
        },
    }}


def _inicio(plano, itens):
    m, r = plano.marca, plano.rotulos
    inicio = json.loads((BASE / 'templates/index.json').read_text(encoding='utf-8'))
    secoes = inicio['sections']
    secoes['hero']['settings'].update(title=m.slogan, tag=m.generated_niche, copy=m.short_description,
                                     label=r.catalogo, secondary=r.sobre)
    secoes['values']['blocks']['digital']['settings']['copy'] = r.entrega
    secoes['collection_banner']['settings'].update(title=m.value_proposition or m.slogan, label=r.catalogo)
    secoes['brand_banner']['settings'].update(title=m.slogan, label=r.catalogo, brand=True)
    secoes['about']['settings'].update(tag=r.sobre, title=m.generated_brand, copy=m.about)
    faq = secoes['faq']
    faq['settings']['title'] = r.perguntas
    perguntas = {f'q{i}': {'type': 'item', 'settings': {'title': p.pergunta, 'copy': p.resposta}}
                 for i, p in enumerate(plano.faq)}
    perguntas['support'] = faq['blocks']['support']
    faq.update(blocks=perguntas, block_order=list(perguntas))
    grupos = {}
    for item in itens:
        nome = item['tipo'] or (r.guias if item['kind'] == 'guia' else r.combos)
        grupos.setdefault(nome, []).append(item['handle'])
    ordem = ['hero', 'values']
    for i, (nome, handles) in enumerate(grupos.items()):
        chave = f'grupo{i}'
        secoes[chave] = {'type': 'featured', 'settings': {
            'title': nome, 'group': slug(nome), 'items': handles, 'band': bool(i % 2), 'limit': 4,
        }}
        ordem.append(chave)
        if i == 0:
            ordem.append('collection_banner')
    ordem.extend(['brand_banner', 'faq', 'about'])
    if len(ordem) > 25:
        ordem.remove('brand_banner')
    return {'sections': {k: secoes[k] for k in ordem}, 'order': ordem}


def pacote_vitrine(pasta: Path, plano: Plano, itens: list[dict], contatos: dict) -> Path:
    loja = pasta / 'LOJA'
    arquivo = loja / 'TEMA/tema-shopify.zip'
    if arquivo.is_file():
        return arquivo
    if not (BASE / 'layout/theme.liquid').is_file():
        raise ErroLoja('O tema de infoprodutos não foi incluído na instalação do Clocap.')
    imagens = {}
    for nome in ('logo', 'hero', 'hero-mobile', 'colecao', 'faixa'):
        ativo = next((f for f in (loja / 'MARCA').glob(f'{nome}.*') if f.suffix in ('.png', '.jpg', '.webp')), None)
        if not ativo:
            raise ErroLoja(f'Imagem ausente na marca da loja: {nome}.')
        imagens[nome + '.png'] = ativo
    extras = {'config/settings_data.json': _configuracao(plano, contatos),
              'templates/index.json': _inicio(plano, itens),
              'templates/product.json': {'sections': {'main': {'type': 'main-product',
                                                              'settings': {'delivery': plano.rotulos.entrega}}},
                                         'order': ['main']}}
    with TemporaryDirectory() as tmp:
        parcial = Path(tmp) / arquivo.name
        with ZipFile(parcial, 'w', ZIP_DEFLATED) as tema:
            for f in sorted(BASE.glob('*/*')):
                if f.suffix not in ('.liquid', '.json', '.js', '.css') or f.name.startswith('.'):
                    continue
                rel = f.relative_to(BASE).as_posix()
                if rel in extras:
                    texto = json.dumps(extras[rel], ensure_ascii=False, indent=2)
                else:
                    texto = f.read_text(encoding='utf-8')
                    if f.suffix == '.liquid':
                        for original, ativo in imagens.items():
                            texto = texto.replace(f"'{original}'", f"'{ativo.name}'")
                tema.writestr(rel, texto)
            for ativo in imagens.values():
                tema.write(ativo, f'assets/{ativo.name}')
        gravar(arquivo, parcial.read_bytes())
    return arquivo
