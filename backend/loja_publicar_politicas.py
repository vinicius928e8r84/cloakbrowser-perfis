import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .loja_infoprodutos import ErroLoja, gravar_json, slug
from .loja_vitrine import ferramenta

TIPOS = {
    'REFUND_POLICY': 'reembolso', 'SHIPPING_POLICY': 'entrega',
    'TERMS_OF_SERVICE': 'termos de serviço', 'CONTACT_INFORMATION': 'contato',
}
MUTACAO = '''mutation($input: ShopPolicyInput!) {
  shopPolicyUpdate(shopPolicy: $input) { shopPolicy { type } userErrors { field message } }
}'''


def dados_publicos(empresa, marca, regional):
    dados = dict(empresa)
    for campo in ('domain', 'contact_email'):
        dados[campo] = re.sub('nomedamarca', slug(marca).replace('-', ''), dados.get(campo, ''), flags=re.I)
    horas = dados.pop('delivery_hours', '')
    prazo = f"within {horas} hour{'s' if horas != '1' else ''}" if horas else ''
    dados.update(business={'address': dados.pop('public_address', '')}, entrega_digital={'prazo': prazo},
                 modelo_loja='infoproduto', currency=regional['currency'], infoproduto=True, privacy_automatica=True)
    return dados


def validar(paginas, dados, catalogo, codigo):
    script = ferramenta('validar_politicas.py')
    python = shutil.which('python3') if getattr(sys, 'frozen', False) else sys.executable
    if not python or not script.is_file():
        raise ErroLoja('Instale o Python 3 e o validador de políticas de criar-loja-payments.')
    with TemporaryDirectory() as temp:
        raiz = Path(temp)
        pasta = raiz / 'LOJA' / 'POLITICAS'
        (pasta / 'SHOPIFY').mkdir(parents=True)
        for tipo, texto in paginas.items():
            (pasta / 'SHOPIFY' / f'{tipo}.html').write_text(texto, encoding='utf-8')
        gravar_json(raiz / 'dados.json', dados)
        gravar_json(raiz / 'catalogo.json', catalogo)
        try:
            resultado = subprocess.run([
                python, '-I', str(script), str(raiz), '--mercado-base', codigo,
                '--dados', str(raiz / 'dados.json'), '--catalogo', str(raiz / 'catalogo.json'),
            ], capture_output=True, timeout=40)
            relatorio = json.loads((pasta / '_VERIFICACAO.json').read_text(encoding='utf-8'))
        except (OSError, ValueError, subprocess.SubprocessError):
            raise ErroLoja('Falha ao verificar as políticas. Nenhuma política foi enviada.') from None
        if resultado.returncode or relatorio.get('ok') is not True:
            erros = [r['regra'] for r in relatorio.get('regras', []) if r['obrigatoria'] and not r['ok']]
            raise ErroLoja('Revise as políticas antes de publicar: ' + '; '.join(erros)[:400])


def publicar(shop, pasta, regional, empresa, catalogo, progresso):
    mercados = {c.strip().upper() for c in regional['market'].split(',')}
    if mercados == {'US'}:
        codigo = 'US'
    elif mercados and mercados <= {'GB', 'UK'}:
        codigo = 'UK'
    else:
        raise ErroLoja('A Shopify usa uma política por tipo. Selecione um único mercado compatível: EUA ou Reino Unido.')
    dados = dados_publicos(empresa, catalogo['marca'], regional)
    if not dados.get('legal_name'):
        raise ErroLoja('Preencha a razão social da empresa em Conta e atualize a loja.')
    obrigatorios = {'endereço': dados['business']['address'], 'prazo de entrega': dados['entrega_digital']['prazo'],
                    'telefone': dados['contact_phone'], 'e-mail': dados['contact_email']}
    faltam = [nome for nome, valor in obrigatorios.items() if not valor]
    if faltam:
        raise ErroLoja('Dados necessários para publicar: ' + ', '.join(faltam) + '. Confira Conta e Contato.')
    base = pasta / 'LOJA' / 'POLITICAS' / codigo
    pendencias = base / '_PENDENCIAS.txt'
    if pendencias.is_file() and 'ERRO:' in pendencias.read_text(encoding='utf-8'):
        raise ErroLoja('Há dados obrigatórios ausentes. Revise as pendências das políticas e atualize a loja.')
    paginas = {}
    for tipo, nome in TIPOS.items():
        arquivo = base / 'SHOPIFY' / f'{tipo}.html'
        texto = arquivo.read_text(encoding='utf-8').strip() if arquivo.is_file() else ''
        if not texto or '{{' in texto or re.search(r'<(?!/?(?:p|ul|li|h[1-3]|strong|br|div)(?: style="[a-zA-Z0-9:;.# -]+")?>)', texto):
            raise ErroLoja(f'Política de {nome} ausente ou inválida. Atualize a loja.')
        paginas[tipo] = texto
    if len(paginas['CONTACT_INFORMATION']) > 1200:
        raise ErroLoja('O bloco de contato ultrapassa 1.200 caracteres. Revise os dados comerciais.')
    validar(paginas, dados, catalogo, codigo)
    def consultar(tipo):
        loja = shop.consulta('{shop{shopPolicies{type body}}}', 'shop')
        if not loja or not isinstance(loja.get('shopPolicies'), list):
            raise ErroLoja('A Shopify não confirmou as políticas da loja.')
        textos = [p.get('body') for p in loja['shopPolicies'] if p['type'] == tipo]
        if len(textos) > 1 or (textos and not isinstance(textos[0], str)):
            raise ErroLoja(f'Confira a política de {TIPOS[tipo]} antes de continuar.')
        return textos[0].strip() if textos else ''

    for tipo, texto in paginas.items():
        progresso(f'Publicando política de {TIPOS[tipo]}')
        anterior = consultar(tipo)
        if anterior == texto:
            continue
        if anterior:
            raise ErroLoja(f'Já existe outra política de {TIPOS[tipo]}. Confira antes de substituir.')
        resposta = shop.consulta(MUTACAO, 'shopPolicyUpdate', {'input': {'type': tipo, 'body': texto}})
        if not resposta or (resposta.get('shopPolicy') or {}).get('type') != tipo or consultar(tipo) != texto:
            raise ErroLoja(f'A Shopify não confirmou a política de {TIPOS[tipo]}.')
