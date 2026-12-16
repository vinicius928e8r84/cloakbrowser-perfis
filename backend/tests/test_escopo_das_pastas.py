from backend.tests.apoio_crm import amizade_aceita, criar_perfil, criar_pessoa, criar_primeiro_admin, criar_tarefa, entrar, sair


def test_acesso_herdado_e_restrito_a_pasta(app_client):
    admin = criar_primeiro_admin(app_client)
    geral = criar_pessoa(app_client, "Geral", "geral@example.test")
    norte = criar_pessoa(app_client, "Norte", "norte@example.test")
    amizade_aceita(admin, geral, norte)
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


def test_permissoes_de_perfis_do_grupo_e_da_pasta(app_client):
    admin = criar_primeiro_admin(app_client)
    operador = criar_pessoa(app_client, "Operador", "operador@example.test")
    leitor = criar_pessoa(app_client, "Leitor", "leitor@example.test", papel="leitor")
    amizade_aceita(admin, operador, leitor)
    ids = [criar_perfil(app_client, nome) for nome in ("Norte", "Sul", "Fora")]
    foto = app_client.get("/api/grupos").json()
    dados = foto["dados"]
    dados["groups"].extend(["Operações", "Outro grupo"])
    dados["subdivisions"].update({"Operações": ["Norte", "Sul"], "Outro grupo": ["Fora"]})
    for pid, grupo, pasta in zip(ids, ("Operações", "Operações", "Outro grupo"), ("Norte", "Sul", "Fora")):
        dados["membership"][pid] = grupo
        dados["subdivisionMembership"][pid] = pasta
    assert app_client.put("/api/grupos", json=foto).is_success

    pedido = {"grupo": "Operações", "pessoa_id": operador["id"]}
    assert app_client.post("/api/grupos/membros", json={**pedido, "permissao_perfis": "gerenciar"}).is_success
    pasta = {**pedido, "subgrupo": "Norte", "permissao_perfis": "ver"}
    resposta = app_client.post("/api/grupos/membros", json=pasta)
    assert resposta.is_success
    membro, = resposta.json()["dados"]["members"]["Operações"]
    assert membro["permissaoPerfis"] == "gerenciar"
    assert membro["permissoesDasPastas"] == {"Norte": "ver"}
    assert app_client.post("/api/grupos/membros", json={**pedido, "permissao_perfis": "administrador"}).status_code == 422
    assert app_client.post("/api/grupos/membros", json={**pedido, "pessoa_id": leitor["id"], "permissao_perfis": "usar"}).status_code == 422

    sair(app_client)
    assert entrar(app_client, operador["email"]).is_success
    escopo = app_client.get("/api/grupos").json()["dados"]["permissoesDosPerfis"]
    assert escopo == {ids[0]: {"usar": False, "editar": False}, ids[1]: {"usar": True, "editar": True}}
    norte, sul, fora = (f"/api/profiles/{pid}" for pid in ids)
    assert app_client.get(norte).is_success
    assert app_client.post(norte + "/stop").status_code == 403
    assert app_client.get(norte + "/cdp/json/version").status_code == 403
    assert app_client.put(norte, json={"name": "Alterado"}).status_code == 403
    assert app_client.put(sul, json={"name": "Alterado"}).is_success
    assert app_client.get(fora).status_code == 403
    assert app_client.post("/api/grupos/membros", json={**pedido, "permissao_perfis": "gerenciar"}).status_code == 403

    sair(app_client)
    assert entrar(app_client, admin["email"]).is_success
    assert app_client.post("/api/grupos/membros", json={**pasta, "permissao_perfis": "usar"}).is_success
    sair(app_client)
    assert entrar(app_client, operador["email"]).is_success
    escopo = app_client.get("/api/grupos").json()["dados"]["permissoesDosPerfis"]
    assert escopo[ids[0]] == {"usar": True, "editar": False}
    assert app_client.put(norte, json={"name": "Ainda bloqueado"}).status_code == 403
