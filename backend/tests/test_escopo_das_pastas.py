from backend.tests.apoio_crm import criar_perfil, criar_pessoa, criar_primeiro_admin, criar_tarefa, entrar, sair


def test_acesso_herdado_e_restrito_a_pasta(app_client):
    criar_primeiro_admin(app_client)
    geral = criar_pessoa(app_client, "Geral", "geral@example.test")
    norte = criar_pessoa(app_client, "Norte", "norte@example.test")
    destinos = ["Principal", "Norte", "Sul"]
    ids = [criar_perfil(app_client, nome) for nome in destinos]
    foto = app_client.get("/api/grupos").json()
    dados = foto["dados"]
    dados["groups"].append("Operações")
    dados["subdivisions"]["Operações"] = destinos
    for pid, sub in zip(ids, destinos):
        dados["membership"][pid] = "Operações"
        dados["subdivisionMembership"][pid] = sub
    assert app_client.put("/api/grupos", json=foto).is_success
    for p, sub in ((geral, None), (norte, "Norte")):
        assert app_client.post("/api/grupos/membros", json={
            "grupo": "Operações", "subgrupo": sub, "pessoa_id": p["id"],
        }).is_success
    tarefas = [criar_tarefa(app_client, sub or "Raiz", mostrar_equipe=True, destino={"grupo": "Operações", "subgrupo": sub})["id"]
               for sub in (None, "Norte", "Sul")]
    for p, visiveis in ((geral, [0, 1, 2]), (norte, [1])):
        sair(app_client)
        assert entrar(app_client, p["email"]).is_success
        escopo = app_client.get("/api/grupos").json()["dados"]
        assert escopo["groups"] == ["Operações"]
        assert escopo["subdivisions"]["Operações"] == [destinos[i] for i in visiveis if destinos[i]]
        assert {x["id"] for x in app_client.get("/api/profiles").json()} == {ids[i] for i in visiveis}
        assert {x["id"] for x in app_client.get("/api/tarefas").json()["itens"]} == {tarefas[i] for i in visiveis}
        for i, pid in enumerate(ids):
            assert app_client.get(f"/api/profiles/{pid}").status_code == (200 if i in visiveis else 403)
    assert app_client.post("/api/tarefas", json={"titulo": "Teste", "destino": {"grupo": "Operações"}}).status_code == 403
