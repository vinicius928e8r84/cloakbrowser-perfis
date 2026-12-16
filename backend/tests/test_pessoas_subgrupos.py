from backend.tests.apoio_crm import amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar, sair


def test_adicionar_pessoa_no_grupo_e_subgrupos(app_client):
    admin = criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador", "operador@example.test")
    amizade_aceita(admin, pessoa)
    inicial = app_client.get("/api/grupos").json()
    inicial["dados"]["groups"].extend(["Loja", "Geral"])
    inicial["dados"]["subdivisions"]["Geral"] = ["Principal"]
    inicial["dados"]["subdivisions"]["Loja"] = ["Norte", "Sul"]
    assert app_client.put("/api/grupos", json=inicial).is_success
    pedido = {"grupo": "Loja", "pessoa_id": pessoa["id"]}
    for sub in (None, "Sul", "Sul", "Norte"):
        assert app_client.post("/api/grupos/membros", json={**pedido, "subgrupo": sub}).is_success
    foto = app_client.get("/api/grupos").json()
    membros = foto["dados"]["members"]["Loja"]
    assert len(membros) == 1 and membros[0]["subgrupos"] == ["Norte", "Sul"]
    assert app_client.post("/api/grupos/membros", json={**pedido, "subgrupo": "Outro"}).status_code == 422
    foto["dados"]["subdivisions"]["Loja"].remove("Sul")
    assert app_client.put("/api/grupos", json=foto).json()["dados"]["members"]["Loja"][0]["subgrupos"] == ["Norte"]
    assert app_client.post("/api/grupos/membros", json={**pedido, "grupo": "Geral"}).is_success
    sair(app_client)
    assert entrar(app_client, pessoa["email"]).is_success
    assert app_client.post("/api/grupos/membros", json=pedido).status_code == 403
