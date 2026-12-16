from backend.tests.apoio_crm import amizade_aceita, criar_pessoa, criar_primeiro_admin, criar_tarefa, entrar, sair


def test_contas_respeitam_o_escopo_de_perfis_e_tarefas(app_client, tmp_db):
    c = app_client
    (tmp_db / "exigir-login-web").touch()
    admin = criar_primeiro_admin(c)
    plus = criar_pessoa(c, "Plus", "plus@example.test", "plus")
    essencial = criar_pessoa(c, "Essencial", "essencial@example.test", "essencial")
    membro = criar_pessoa(c, "Membro", "membro@example.test")
    amizade_aceita(admin, plus, essencial, membro)
    externo = criar_pessoa(c, "Externo", "externo@example.test")
    for grupo in ("Equipe A", "Equipe B"):
        assert c.post("/api/grupos", json={"nome": grupo, "primeira": "Principal"}).status_code == 201
    for pessoa in (plus, essencial, membro):
        dados = {"pessoa_id": pessoa["id"], "grupo": "Equipe A"}
        if pessoa == plus:
            dados["gerenciar"] = True
        assert c.post("/api/grupos/membros", json=dados).status_code == 200
    assert c.post("/api/grupos/membros", json={"pessoa_id": plus["id"], "grupo": "Equipe B"}).is_success
    base = {"name": "Perfil de teste", "proxy": "http://127.0.0.1:9000"}
    existente = c.post("/api/profiles", json={**base, "name": "Perfil do grupo", "grupo": "Equipe A", "subdivisao": "Principal"})
    assert existente.status_code == 201

    tarefa = criar_tarefa(c, "Separar documentos", responsavel_id=membro["id"],
                          destino={"grupo": "Equipe A", "subgrupo": None})
    tarefa_externa = criar_tarefa(c, "Tarefa de outra equipe", destino={"grupo": "Equipe B", "subgrupo": None})
    rota_tarefa = f"/api/tarefas/{tarefa['id']}"
    rota_externa = f"/api/tarefas/{tarefa_externa['id']}"

    sair(c)
    assert c.get("/api/auth/status").json()["conta_obrigatoria"]
    assert c.get("/api/profiles").status_code == 401
    assert c.post("/api/pessoas", json={"papel": "fundador"}).status_code == 401
    assert c.post("/api/pessoas/primeiro-admin", json={
        "nome": "Outro", "email": "outro@example.test", "senha": "senha-de-teste",
    }).status_code == 409
    assert entrar(c, plus["email"]).is_success
    assert c.get("/api/grupos").json()["dados"]["gruposGerenciados"] == ["Equipe A"]
    assert c.put(f"/api/profiles/{existente.json()['id']}", json={"notes": "Perfil que já existia"}).is_success
    assert c.post("/api/profiles", json=base).status_code == 403
    assert c.post("/api/profiles", json={**base, "grupo": "Equipe B", "subdivisao": "Principal"}).status_code == 403
    resposta = c.post("/api/profiles", json={**base, "grupo": "Equipe A", "subdivisao": "Principal"})
    assert resposta.status_code == 201, resposta.text
    perfil = resposta.json()["id"]
    rota_perfil = f"/api/profiles/{perfil}"
    assert c.put(rota_perfil, json={"notes": "Nota do Plus"}).is_success
    mover = {"profile_id": perfil, "grupo": "Equipe A", "subgrupo": "Principal"}
    assert c.post("/api/grupos/mover-perfil", json=mover).is_success
    assert c.post("/api/grupos/mover-perfil", json={**mover, "grupo": "Equipe B"}).status_code == 403
    assert c.get(rota_tarefa).json()["pode_gerenciar"]
    assert c.put(rota_tarefa, json={"responsavel_id": externo["id"]}).status_code == 403
    assert c.put(rota_tarefa, json={"responsavel_id": essencial["id"]}).is_success
    assert c.put(rota_externa, json={"titulo": "Fora do grupo"}).status_code == 404
    assert c.post("/api/tarefas", json={"titulo": "Conferir perfil", "responsavel_id": membro["id"],
                                       "destino": {"grupo": "Equipe A", "subgrupo": None}}).status_code == 201
    assert c.post("/api/convidados/privilegiados", json={
        "nome": "Convidado", "email": "convite@example.test", "papel": "operador", "grupo": "Equipe B",
    }).status_code == 403
    assert c.put(f"/api/pessoas/{admin['id']}", json={"nome": "Alterado"}).status_code == 403

    assert entrar(c, essencial["email"]).is_success
    assert c.get(rota_perfil).is_success
    assert c.put(rota_perfil, json={"notes": "Fora do escopo"}).status_code == 403
    assert c.post("/api/profiles", json={**base, "name": "No grupo", "grupo": "Equipe A", "subdivisao": "Principal"}).status_code == 403
    pessoal = c.post("/api/profiles", json={**base, "name": "Pessoal"})
    assert pessoal.status_code == 201
    rota_pessoal = f"/api/profiles/{pessoal.json()['id']}"
    assert c.put(rota_pessoal, json={"notes": "Nota pessoal"}).is_success
    assert c.put(rota_tarefa, json={"prioridade": "alta"}).status_code == 403
    assert c.put(rota_tarefa, json={"estado": "feito"}).is_success

    assert entrar(c, membro["email"]).is_success
    assert c.get(rota_perfil).is_success
    assert c.get(rota_pessoal).status_code == 403
    assert c.put(rota_perfil, json={"notes": "Fora do escopo"}).status_code == 403
    assert c.post(rota_perfil + "/duplicate").status_code == 403
    assert c.post("/api/profiles", json={**base, "name": "Sem permissão"}).status_code == 403
    assert c.post("/api/tarefas", json={"titulo": "Sem permissão"}).status_code == 403
    atribuida = next(t for t in c.get("/api/tarefas").json()["itens"] if t["titulo"] == "Conferir perfil")
    assert atribuida["pode_editar"] and not atribuida["pode_gerenciar"]
    assert c.put(f"/api/tarefas/{atribuida['id']}", json={"estado": "feito"}).is_success
    assert c.post(rota_perfil + "/stop").status_code == 404

    assert entrar(c, admin["email"]).is_success
    assert c.post("/api/grupos/membros", json={"pessoa_id": plus["id"], "grupo": "Equipe A", "gerenciar": False}).is_success
    assert entrar(c, plus["email"]).is_success
    assert c.put(rota_perfil, json={"notes": "Gestão revogada"}).status_code == 403
