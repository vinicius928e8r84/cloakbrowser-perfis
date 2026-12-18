from uuid import uuid4

from . import execucoes_agente, loja_publicar_politicas
from .loja_infoprodutos import ErroLoja


def executar(perfil, shop, pasta, regional, empresa, catalogo, tema, etapa):
    passos = {
        'politicas': ('Verificando políticas da loja', lambda: loja_publicar_politicas.publicar(
            shop, pasta, regional, empresa, catalogo, lambda msg: etapa(msg, 'politicas'))),
        'produtos': ('Validando produtos e canal de vendas', lambda: publicar_produtos(
            shop, catalogo, lambda msg: etapa(msg, 'produtos'))),
        'tema': ('Ativando tema principal', lambda: publicar_tema(shop, tema)),
    }
    chave = perfil, uuid4(), 1, list(passos)
    registro = execucoes_agente.registrar(*chave, 0)
    for nome, (mensagem, acao) in passos.items():
        etapa(mensagem, nome)
        registro = execucoes_agente.registrar(*chave, registro['revisao'], nome, 'em_andamento')
        try:
            acao()
        except Exception:
            execucoes_agente.registrar(*chave, registro['revisao'], nome, 'nao_confirmado')
            raise
        registro = execucoes_agente.registrar(*chave, registro['revisao'], nome, 'confirmado')


def canal_online(shop):
    canais = shop.consulta('''{publications(first:50){nodes{id channels(first:2){nodes{handle name}}}
                              pageInfo{hasNextPage}}}''', 'publications')
    ids = []
    for publicacao in canais['nodes']:
        lista = (publicacao['channels'] or {}).get('nodes', [])
        if len(lista) == 1 and (lista[0]['handle'] == 'online-store' or lista[0]['name'] in (
                'Online Store', 'Loja virtual', 'Loja online')):
            ids.append(publicacao['id'])
    if canais['pageInfo']['hasNextPage']:
        raise ErroLoja('Não foi possível verificar todos os canais de vendas da loja.')
    if len(ids) != 1:
        raise ErroLoja('Não foi possível identificar um único canal Loja virtual na Shopify.')
    return ids[0]


def publicar_produtos(shop, catalogo, progresso):
    canal = canal_online(shop)
    def reler(item, esperado=None):
        produto = shop.consulta('''query($id:ProductIdentifierInput!, $canal:ID!){
          productByIdentifier(identifier:$id){id vendor status publishedOnPublication(publicationId:$canal)
          variants(first:2){nodes{sku inventoryItem{requiresShipping}}}}}''', 'productByIdentifier',
          {'id': {'handle': item['handle']}, 'canal': canal})
        variantes = produto['variants']['nodes'] if produto else []
        if (not produto or (esperado and produto['id'] != esperado) or produto['vendor'] != catalogo['marca'] or produto['status'] not in ('DRAFT', 'ACTIVE')
                or len(variantes) != 1 or variantes[0]['sku'] != item['variantes'][0]['sku']
                or variantes[0]['inventoryItem']['requiresShipping']):
            raise ErroLoja(f"Confira o rascunho de {item['titulo']} antes de publicar.")
        return produto

    itens = [(item, reler(item)['id']) for item in catalogo['produtos']]
    for n, (item, identificador) in enumerate(itens, 1):
        progresso(f'Publicando produto {n} de {len(itens)} no canal Loja virtual')
        produto = reler(item, identificador)
        if produto['status'] != 'ACTIVE':
            resultado = shop.consulta('''mutation($id:ID!){productUpdate(product:{id:$id,status:ACTIVE}){
              product{status} userErrors{message}}}''', 'productUpdate', {'id': produto['id']})
            if (resultado['product'] or {}).get('status') != 'ACTIVE':
                raise ErroLoja(f'Ativação do produto {n} não confirmada.')
            produto = reler(item, identificador)
            if produto['status'] != 'ACTIVE':
                raise ErroLoja(f'Ativação do produto {n} não persistiu.')
        if not produto['publishedOnPublication']:
            resultado = shop.consulta('''mutation($id:ID!, $canal:ID!){
              publishablePublish(id:$id,input:[{publicationId:$canal}]){
              publishable{publishedOnPublication(publicationId:$canal)} userErrors{message}}}''',
              'publishablePublish', {'id': produto['id'], 'canal': canal})
            if not (resultado['publishable'] or {}).get('publishedOnPublication'):
                raise ErroLoja(f'Publicação do produto {n} não confirmada.')
            final = reler(item, identificador)
            if final['status'] != 'ACTIVE' or not final['publishedOnPublication']:
                raise ErroLoja(f'Publicação do produto {n} não persistiu.')


def publicar_tema(shop, tema):
    def consultar():
        return shop.consulta('query($id:ID!){theme(id:$id){role}}', 'theme', {'id': tema}) or {}

    atual = consultar()
    if atual.get('role') == 'MAIN':
        return
    if atual.get('role') != 'UNPUBLISHED':
        raise ErroLoja('Confira o estado do tema antes de ativá-lo.')
    resultado = shop.consulta('''mutation($id:ID!){themePublish(id:$id){theme{id role} userErrors{message}}}''',
                              'themePublish', {'id': tema})
    if (resultado['theme'] or {}).get('role') != 'MAIN' or consultar().get('role') != 'MAIN':
        raise ErroLoja('A Shopify não confirmou o tema como principal.')
