from .loja_infoprodutos import ErroLoja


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
    itens = []
    for item in catalogo['produtos']:
        produto = shop.consulta('''query($id:ProductIdentifierInput!, $canal:ID!){
          productByIdentifier(identifier:$id){id vendor status publishedOnPublication(publicationId:$canal)
          variants(first:2){nodes{sku inventoryItem{requiresShipping}}}}}''', 'productByIdentifier',
          {'id': {'handle': item['handle']}, 'canal': canal})
        variantes = produto['variants']['nodes'] if produto else []
        if (not produto or produto['vendor'] != catalogo['marca'] or produto['status'] not in ('DRAFT', 'ACTIVE')
                or len(variantes) != 1 or variantes[0]['sku'] != item['variantes'][0]['sku']
                or variantes[0]['inventoryItem']['requiresShipping']):
            raise ErroLoja(f"Confira o rascunho de {item['titulo']} antes de publicar.")
        itens.append(produto)
    for n, produto in enumerate(itens, 1):
        progresso(f'Publicando produto {n} de {len(itens)} no canal Loja virtual')
        if produto['status'] != 'ACTIVE':
            resultado = shop.consulta('''mutation($id:ID!){productUpdate(product:{id:$id,status:ACTIVE}){
              product{status} userErrors{message}}}''', 'productUpdate', {'id': produto['id']})
            if (resultado['product'] or {}).get('status') != 'ACTIVE':
                raise ErroLoja(f'Ativação do produto {n} não confirmada.')
        if not produto['publishedOnPublication']:
            resultado = shop.consulta('''mutation($id:ID!, $canal:ID!){
              publishablePublish(id:$id,input:[{publicationId:$canal}]){
              publishable{publishedOnPublication(publicationId:$canal)} userErrors{message}}}''',
              'publishablePublish', {'id': produto['id'], 'canal': canal})
            if not (resultado['publishable'] or {}).get('publishedOnPublication'):
                raise ErroLoja(f'Publicação do produto {n} não confirmada.')


def publicar_tema(shop, tema):
    atual = shop.consulta('query($id:ID!){theme(id:$id){role}}', 'theme', {'id': tema})
    if atual and atual['role'] == 'MAIN':
        return
    resultado = shop.consulta('''mutation($id:ID!){themePublish(id:$id){theme{id role} userErrors{message}}}''',
                              'themePublish', {'id': tema})
    if (resultado['theme'] or {}).get('role') != 'MAIN':
        raise ErroLoja('A Shopify não confirmou o tema como principal.')
