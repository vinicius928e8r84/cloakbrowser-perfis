from backend.tests.apoio_crm import criar_perfil, criar_primeiro_admin, criar_tarefa


def test_tarefa_guarda_subgrupo_com_ou_sem_perfil(app_client):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil de teste")
    estado = app_client.get("/api/grupos").json()
    dados = estado["dados"]
    dados["groups"].append("Operações")
    dados["subdivisions"]["Operações"] = ["Lojas"]
    dados["membership"][perfil] = "Operações"
    dados["subdivisionMembership"][perfil] = "Lojas"
    assert app_client.put("/api/grupos", json=estado).status_code == 200

    destino = {"grupo": "Operações", "subgrupo": "Lojas"}
    for links in ([], [{"kind": "perfil", "ref_id": perfil}]):
        tarefa = criar_tarefa(app_client, "Organizar catálogo", destino=destino, links=links)
        detalhe = app_client.get(f"/api/tarefas/{tarefa['id']}").json()
        assert any(v["kind"] == "grupo" and v["rotulo"] == "Operações / Lojas" for v in detalhe["links"])

    invalida = {"titulo": "Outra", "destino": {"grupo": "Geral"}, "links": links}
    assert app_client.post("/api/tarefas", json=invalida).status_code == 422
    assert len(app_client.get("/api/tarefas").json()["itens"]) == 2
