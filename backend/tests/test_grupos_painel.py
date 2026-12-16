from backend import database
from backend.tests.apoio_crm import SENHA, amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar, sair


def test_grupo_compartilhado_com_equipes_e_perfil(app_client):
    admin = criar_primeiro_admin(app_client)
    perfil = database.create_profile("Teste")["id"]
    pessoa = criar_pessoa(app_client, "Pessoa", "membro@example.test")
    amizade_aceita(admin, pessoa)
    inicial = app_client.get("/api/grupos").json()
    assert inicial["dados"]["groups"] == ["Geral"]
    dados = inicial["dados"]
    dados["groups"].append("Equipe")
    dados["subdivisions"]["Equipe"] = ["Sul"]
    dados["membership"][perfil] = "Equipe"
    dados["subdivisionMembership"][perfil] = "Sul"
    dados["members"]["Equipe"] = [{"email": pessoa["email"]}]
    salvo = app_client.put("/api/grupos", json=inicial)
    assert salvo.status_code == 200
    assert app_client.put("/api/grupos", json=inicial).status_code == 409
    database.init_db()
    assert app_client.get("/api/grupos").json() == salvo.json()
    equipe = app_client.get("/api/equipes").json()["itens"][0]
    assert equipe["nome"] == "Equipe"
    assert equipe["membros"][0]["id"] == pessoa["id"]
    atual = salvo.json()
    atual["dados"]["members"]["Equipe"] = []
    assert app_client.put("/api/grupos", json=atual).status_code == 200
    assert app_client.get("/api/equipes").json()["itens"][0]["membros"] == []


def test_grupos_exigem_admin_e_validam_antes_de_salvar(app_client):
    criar_primeiro_admin(app_client)
    criar_pessoa(app_client, "Membro", "pessoa@example.test")
    inicial = app_client.get("/api/grupos").json()
    inicial["dados"]["groups"].append("Teste")
    inicial["dados"]["membership"]["inexistente"] = "Teste"
    assert app_client.put("/api/grupos", json=inicial).status_code == 422
    assert app_client.get("/api/equipes").json()["itens"] == []
    sair(app_client)
    assert entrar(app_client, "pessoa@example.test", SENHA).status_code == 200
    assert app_client.put("/api/grupos", json=inicial).status_code == 403


def test_troca_nao_deixa_a_sessao_anterior_ativa(app_client):
    from backend.tests.apoio_crm import token_atual

    criar_primeiro_admin(app_client)
    criar_pessoa(app_client, "Operador", "operador@example.test")
    anterior = token_atual(app_client)
    assert entrar(app_client, "operador@example.test").status_code == 200
    assert app_client.get("/api/sessao").json()["pessoa"]["nome"] == "Operador"
    assert app_client.get("/api/sessao", headers={"cookie": f"auth_token={anterior}"}).json()["modo"] == "aberto"


def test_troca_preserva_autenticacao_da_maquina(app_client, monkeypatch):
    from backend import main
    import secrets

    chave = secrets.token_urlsafe()
    monkeypatch.setattr(main, "AUTH_TOKEN", chave)
    assert app_client.post("/api/auth/login", json={"token": chave}).is_success
    criar_primeiro_admin(app_client)
    assert app_client.get("/api/auth/status").json()["authenticated"]
    assert app_client.get("/api/sessao").json()["modo"] == "sessao"
    sair(app_client)
    assert app_client.get("/api/sessao").json()["modo"] == "token_maquina"


def test_editar_subdivisao_preserva_dono_e_membros_da_equipe_existente(app_client):
    pessoa = criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Operações"}).json()
    caminho = f"/api/equipes/{equipe['id']}/membros"
    app_client.post(caminho, json={"pessoa_id": pessoa["id"], "papel": "dono"})
    antes = app_client.get(caminho).json()
    foto = app_client.get("/api/grupos").json()
    foto["dados"]["subdivisions"]["Operações"].append("Norte")
    assert app_client.put("/api/grupos", json=foto).is_success
    assert app_client.get(caminho).json() == antes


def test_contato_sem_conta_segue_vinculado_sem_criar_login(app_client):
    foto = app_client.get("/api/grupos").json()
    foto["dados"]["groups"].append("Geral")
    foto["dados"]["subdivisions"]["Geral"] = ["Principal"]
    foto["dados"]["users"] = [{"name": "Teste", "email": "teste@example.test", "id": "1"}]
    foto["dados"]["members"]["Geral"] = [{"email": "teste@example.test"}]
    assert app_client.put("/api/grupos", json=foto).is_success
    assert app_client.get("/api/grupos").json()["dados"]["members"]["Geral"][0]["email"] == "teste@example.test"
    assert app_client.get("/api/pessoas").json()["itens"] == []


def test_editar_grupo_com_subdivisao_inexistente_desfaz_toda_a_mudanca(app_client):
    perfil = database.create_profile("Perfil")["id"]
    inicial = app_client.get("/api/grupos").json()
    dados = inicial["dados"]
    dados["groups"].append("Loja")
    dados["membership"][perfil] = "Loja"
    dados["subdivisionMembership"][perfil] = "Outra"
    assert app_client.put("/api/grupos", json=inicial).status_code == 422
    assert app_client.get("/api/grupos").json()["versao"] == inicial["versao"]


def test_grupo_conserva_a_ultima_subdivisao(app_client):
    assert app_client.post("/api/grupos", json={"nome": "Loja", "primeira": "Operação"}).is_success
    anterior = app_client.get("/api/grupos").json()
    acao = {"versao": anterior["versao"], "grupo": "Loja", "sub": "Operação", "acao": "excluir"}
    assert app_client.post("/api/grupos/acao", json=acao).status_code == 422
    anterior["dados"]["subdivisions"]["Loja"] = []
    assert app_client.put("/api/grupos", json=anterior).status_code == 422
    assert app_client.get("/api/grupos").json()["dados"]["subdivisions"]["Loja"] == ["Operação"]


def test_catalogos_de_tags_por_conta_e_pasta(app_client):
    c = app_client
    admin = criar_primeiro_admin(c)
    membro = criar_pessoa(c, "Membro", "membro@example.test")
    amizade_aceita(admin, membro)
    for grupo in ("Estúdio", "Loja"):
        assert c.post("/api/grupos", json={"nome": grupo, "primeira": "Entrada"}).is_success
    foto = c.get("/api/grupos").json()
    pessoal = [{"tag": "Privada", "color": None}]
    estudio = [{"tag": "Revisar", "color": None}]
    loja = [{"tag": "Vendas", "color": None}]
    pastas = {"Estúdio": {"Entrada": estudio}, "Loja": {"Entrada": loja}}
    foto["dados"].update(tagsPerfis=pessoal, tagsPastas=pastas)
    assert c.put("/api/grupos", json=foto).is_success
    legado = c.get("/api/grupos").json()
    assert legado["dados"].pop("tagsPerfis") == pessoal
    assert legado["dados"].pop("tagsPastas") == pastas
    assert c.put("/api/grupos", json=legado).is_success
    assert c.post("/api/grupos/membros", json={"grupo": "Estúdio", "subgrupo": "Entrada",
                                             "pessoa_id": membro["id"]}).is_success
    assert entrar(c, membro["email"]).is_success
    visiveis = c.get("/api/grupos").json()["dados"]
    assert visiveis["tagsPerfis"] == []
    assert visiveis["tagsPastas"] == {"Estúdio": {"Entrada": estudio}}
