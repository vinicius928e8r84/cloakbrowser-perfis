from backend.tests.apoio_crm import criar_pessoa, criar_primeiro_admin, entrar


def test_excluir_e_recadastrar_com_identidade_nova(app_client):
    admin = criar_primeiro_admin(app_client)
    anterior = criar_pessoa(app_client, "Convidado", "convidado@example.com")
    rota = "/api/convidados/excluir-cadastro"
    assert app_client.post(rota, json={"email": admin["email"]}).status_code == 403
    assert app_client.post(rota, json={"email": anterior["email"]}).status_code == 200
    assert entrar(app_client, anterior["email"]).status_code == 401
    novo = criar_pessoa(app_client, "Novo", anterior["email"])
    assert anterior["id"] != novo["id"]
    assert app_client.get("/api/pessoas/" + anterior["id"]).status_code == 404
