from backend.tests.apoio_crm import SENHA, criar_pessoa, criar_primeiro_admin, entrar


def test_admin_convida_usuario_e_usuario_nao_pode_convidar(app_client):
    criar_primeiro_admin(app_client)
    admin = criar_pessoa(app_client, "Admin", "admin2@example.com", "admin")
    entrar(app_client, admin["email"])
    rota = "/api/convidados/privilegiados"
    dados = {"nome": "Pessoa", "email": "pessoa@example.com", "papel": "operador", "permissoes": {"acessos": ["geral.tarefas"]}}
    criado = app_client.post(rota, json=dados)
    assert criado.status_code == 201
    codigo = criado.json()["codigo"]
    assert app_client.get(rota).json()[0]["estado"] == "pendente"
    assert app_client.get(rota).json()[0]["gerenciavel"]
    assert app_client.put(rota+"/permissoes", json={"codigo": codigo, "permissoes": {"acessos": ["geral.metas"]}}).status_code == 200
    aceito = app_client.post(rota + "/aceitar", json={"email": dados["email"], "codigo": codigo, "senha": SENHA})
    assert aceito.status_code == 201 and aceito.json()["papel"] == "operador"
    [cadastrado] = app_client.get(rota).json()
    assert (cadastrado["estado"], cadastrado["papel"]) == ("cadastrado", "operador")
    assert cadastrado["codigo"] == codigo
    assert cadastrado["convidadoPor"] == criado.json()["convidadoPor"] == {
        "nome": admin["nome"], "email": admin["email"], "papel": "admin",
    }
    assert cadastrado["permissoes"]["acessos"] == ["geral.metas"]
    entrar(app_client, dados["email"])
    for papel in ("fundador", "admin", "operador"):
        pedido = dict(dados, papel=papel, email="outra@example.com")
        assert app_client.post(rota, json=pedido).status_code == 403
        assert app_client.post("/api/pessoas", json=pedido).status_code == 403
