from backend.tests.apoio_crm import criar_primeiro_admin, criar_pessoa, entrar


def test_solicitacao_de_amizade(app_client):
    client = app_client
    rota = "/api/amigos"
    origem = criar_primeiro_admin(client)
    alvo = criar_pessoa(client, "Amigo", "amigo@example.com", "plus")
    dados = {"apelido": "Parceiro", "email": "ausente@example.com"}
    assert client.post(rota, json=dados).status_code == 404
    assert client.post(rota, json=dict(dados, email=origem["email"])).status_code == 422
    dados["email"] = alvo["email"].upper()
    pedido = client.post(rota, json=dados)
    assert pedido.status_code == 201
    [enviada] = pedido.json()["enviadas"]
    resposta = rota + "/" + enviada["id"]
    assert client.put(resposta, json={"aceitar": True}).status_code == 404
    entrar(client, alvo["email"])
    assert client.post(rota, json=dict(dados, email=origem["email"])).status_code == 409
    assert client.get(rota).json()["recebidas"][0]["nome"] == origem["nome"]
    assert client.put(resposta, json={"aceitar": False}).json()["recebidas"] == []
    entrar(client, origem["email"])
    novo = client.post(rota, json=dados).json()["enviadas"][0]
    entrar(client, alvo["email"])
    aceito = client.put(rota + "/" + novo["id"], json={"aceitar": True})
    assert aceito.json()["amigos"][0]["email"] == origem["email"]
    entrar(client, origem["email"])
    assert client.get(rota).json()["amigos"][0]["nome"] == "Parceiro"
