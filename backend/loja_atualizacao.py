"""Atualizações locais do pacote existente, sem criação de recursos na Shopify."""
import json
import re
import shutil
from hashlib import sha256
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

from . import loja_infoprodutos as info, loja_politicas, loja_publicar_politicas, loja_vitrine


def assinatura(valor):
    return sha256(json.dumps(valor, sort_keys=True).encode()).hexdigest()


def estrutura(loja, arquivos):
    dados = loja.model_dump(mode='json', exclude={
        'marketing_channels', 'marketing', 'use_store_marketing', 'verification', 'verification_count',
        'random_brand', 'brand', 'random_niche', 'niche', 'branding', 'branding_manual_fields', 'use_auto_branding',
    })
    dados['imagens'] = {k: sha256(v).hexdigest() for k, v in arquivos.items()}
    return assinatura(dados)


def conferir(pasta, estado, loja, pedidos, arquivos):
    if not (pasta / 'loja-infoprodutos.zip').is_file():
        raise info.ErroLoja('Pacote original indisponível. Nenhuma loja foi criada.')
    plano = info.Plano.model_validate_json((pasta / 'plano.json').read_bytes())
    marca = plano.marca.model_dump()
    outro = ((not loja.random_brand and loja.brand.strip() and loja.brand.strip() != plano.marca.generated_brand)
             or (not loja.random_niche and loja.niche.strip() and loja.niche.strip() != plano.marca.generated_niche)
             or any(marca.get(k) != v for k, v in info._manual(loja).items()))
    if estado.get('estrutura'):
        outro = outro or estado['estrutura'] != estrutura(loja, arquivos)
    else:
        catalogo = json.loads((pasta / 'LOJA/PRODUTOS/produtos.json').read_bytes())
        itens = catalogo['produtos']
        outro = outro or catalogo['moeda'] != info.mercado(loja)['currency'] or len(itens) != len(pedidos)
        for item, pedido in zip(itens, pedidos):
            outro = outro or (pedido.nome and item['titulo'] != pedido.nome) or (
                item['variantes'][0]['preco'] != float(pedido.preco) or (item['kind'] == 'combo') != (pedido.tipo == 'combo'))
        for nome, dados in arquivos.items():
            if not any(p.read_bytes() == dados for p in (pasta / 'LOJA/MARCA').glob(nome + '.*')):
                outro = True
    if outro:
        raise info.ErroLoja('Esta edição altera a estrutura da loja. Atualize apenas Contato ou Redes Sociais. O pacote original foi preservado.')
    return plano


def aberturas(pasta):
    campos = ('reembolso', 'entrega', 'privacidade', 'termos', 'contato')
    valores = {}
    for campo, tipo in zip(campos, loja_publicar_politicas.TIPOS):
        pagina = (pasta / 'SHOPIFY' / f'{tipo}.html').read_text(encoding='utf-8')
        trecho = re.search(r'</strong><br>(.*?)</p>', pagina)
        if not trecho:
            raise info.ErroLoja('Não foi possível preservar os textos das políticas. O pacote foi mantido.')
        valores[campo] = unescape(trecho[1])
    return loja_politicas.Aberturas(**valores)


def aplicar(pasta: Path, estado, loja, pedidos, arquivos, empresa):
    plano = conferir(pasta, estado, loja, pedidos, arquivos)
    regional = info.mercado(loja)
    contatos = loja_publicar_politicas.dados_publicos(empresa, plano.marca.generated_brand, regional)
    alterados = []
    with TemporaryDirectory(dir=pasta.parent, prefix='.edicao-') as tmp:
        previa = Path(tmp) / 'previa'
        shutil.copytree(pasta / 'LOJA', previa / 'LOJA')
        if estado.get('contatos') != assinatura(empresa):
            politicas = Path('LOJA/POLITICAS')
            codigo = 'UK' if regional['market'].upper() in ('GB', 'UK') else 'US'
            textos = aberturas(pasta / politicas / codigo)
            (previa / politicas / 'REVISAR.txt').unlink(missing_ok=True)
            loja_vitrine.politicas(previa, regional, contatos, plano, [], '', '', textos=textos)
            alterados.append(politicas)
        if loja.marketing.startswith('plano-redes-v1:'):
            novo = info.Plano.model_validate({**plano.model_dump(), 'redes': json.loads(loja.marketing.split(':', 1)[1])})
            if novo.redes != plano.redes:
                redes = Path('LOJA/REDES SOCIAIS/plano.json')
                info.gravar_json(previa / redes, novo.model_dump(mode='json')['redes'])
                info.gravar_json(previa / 'plano.json', novo.model_dump(mode='json'))
                alterados.extend([redes, Path('plano.json')])
        if not alterados:
            return
        loja_vitrine.compactar(previa)
        alterados.append(Path('loja-infoprodutos.zip'))
        anteriores = []
        try:
            for relativo in alterados:
                original = pasta / relativo
                backup = Path(tmp) / 'original' / relativo
                backup.parent.mkdir(parents=True, exist_ok=True)
                original.rename(backup)
                anteriores.append((original, backup, previa / relativo))
                (previa / relativo).rename(original)
        except OSError:
            for original, backup, novo in reversed(anteriores):
                if original.exists():
                    original.rename(novo)
                backup.rename(original)
            raise
