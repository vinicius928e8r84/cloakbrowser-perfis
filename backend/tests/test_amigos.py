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


def test_compartilhamento_exige_amizade_aceita_nos_dois_sentidos(app_client):
    client = app_client
    origem = criar_primeiro_admin(client)
    alvo = criar_pessoa(client, "Usuário Essencial", "amigo@example.test", "essencial")
    outro = criar_pessoa(client, "Conta sem vínculo", "outro@example.test")
    assert client.get("/api/pessoas?escopo=amigos").json()["itens"] == []
    assert client.get("/api/pessoas?escopo=membros").json()["itens"] == []
    grupo = client.post("/api/grupos", json={"nome": "Operações", "primeira": "Sul"})
    assert grupo.is_success
    pessoal = client.post("/api/profiles", json={"name": "Avulso"}).json()["id"]
    rota_perfil = f"/api/profiles/{pessoal}/acesso"
    pasta = {"grupo": "Operações", "subgrupo": "Sul", "pessoa_id": alvo["id"]}
    pedido = client.post("/api/amigos", json={"apelido": "Amigo", "email": alvo["email"]})
    pid = pedido.json()["enviadas"][0]["id"]

    assert client.get("/api/pessoas?escopo=amigos").json()["itens"] == []
    assert client.post("/api/grupos/membros", json=pasta).status_code == 403
    assert client.post(rota_perfil, json={"pessoa_id": alvo["id"]}).status_code == 403

    assert entrar(client, alvo["email"]).is_success
    assert client.put(f"/api/amigos/{pid}", json={"aceitar": True}).is_success
    assert [p["id"] for p in client.get("/api/pessoas?escopo=amigos").json()["itens"]] == [origem["id"]]
    assert client.get(f"/api/profiles/{pessoal}").status_code == 403
    perfil_do_amigo = client.post("/api/profiles", json={"name": "Outro avulso"}).json()["id"]
    assert client.post(f"/api/profiles/{perfil_do_amigo}/acesso", json={"pessoa_id": origem["id"]}).is_success

    assert entrar(client, origem["email"]).is_success
    assert [p["id"] for p in client.get("/api/pessoas?escopo=amigos").json()["itens"]] == [alvo["id"]]
    assert client.get(f"/api/profiles/{perfil_do_amigo}").is_success
    assert client.post("/api/grupos/membros", json=pasta).is_success
    membro = next(m for m in client.get("/api/grupos").json()["dados"]["members"]["Operações"]
                  if m["email"] == alvo["email"])
    assert membro["raiz"] is False and membro["subgrupos"] == ["Sul"]
    assert client.post("/api/grupos/membros", json={**pasta, "subgrupo": None}).is_success
    assert client.post(rota_perfil, json={"pessoa_id": alvo["id"]}).is_success
    assert client.post(rota_perfil, json={"pessoa_id": outro["id"]}).status_code == 403

    assert entrar(client, alvo["email"]).is_success
    assert client.get(f"/api/profiles/{pessoal}").is_success
