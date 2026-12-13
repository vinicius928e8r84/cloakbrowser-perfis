from __future__ import annotations

from starlette.testclient import TestClient

from backend.tests.apoio_crm import SENHA, criar_primeiro_admin, entrar, sair


def test_criar_pessoa_e_listar(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas",
        json={"nome": "Operador Um", "email": "operador@exemplo.com", "papel": "operador", "senha": SENHA},
    )
    assert resposta.status_code == 201
    assert "senha_hash" not in resposta.json()
    itens = app_client.get("/api/pessoas").json()["itens"]
    emails = {item["email"] for item in itens}
    assert emails == {"admin@exemplo.com", "operador@exemplo.com"}


def test_email_repetido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas",
        json={"nome": "Outro nome", "email": "ADMIN@exemplo.com", "papel": "operador", "senha": SENHA},
    )
    assert resposta.status_code == 409


def test_email_invalido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas",
        json={"nome": "Sem arroba", "email": "sem-arroba", "papel": "operador", "senha": SENHA},
    )
    assert resposta.status_code == 422


def test_papel_invalido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas",
        json={"nome": "Papel estranho", "email": "papel@exemplo.com", "papel": "dono", "senha": SENHA},
    )
    assert resposta.status_code == 422


def test_operador_nao_cria_pessoa(app_client: TestClient):
    criar_primeiro_admin(app_client)
    app_client.post(
        "/api/pessoas",
        json={"nome": "Operador Um", "email": "operador@exemplo.com", "papel": "operador", "senha": SENHA},
    )
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    resposta = app_client.post(
        "/api/pessoas",
        json={"nome": "Terceiro", "email": "terceiro@exemplo.com", "papel": "leitor", "senha": SENHA},
    )
    assert resposta.status_code == 403


def test_ultimo_admin_nao_pode_ser_desativado(app_client: TestClient):
    pessoa = criar_primeiro_admin(app_client)
    resposta = app_client.delete(f"/api/pessoas/{pessoa['id']}")
    assert resposta.status_code == 403


def test_desativar_pessoa_com_dois_admins_funciona(app_client: TestClient):
    criar_primeiro_admin(app_client)
    segundo = app_client.post(
        "/api/pessoas",
        json={"nome": "Admin Dois", "email": "admin.dois@exemplo.com", "papel": "admin", "senha": SENHA},
    ).json()
    resposta = app_client.delete(f"/api/pessoas/{segundo['id']}")
    assert resposta.status_code == 200
    assert resposta.json()["ativo"] is False


def test_pessoa_muda_o_proprio_nome_mas_nao_o_papel(app_client: TestClient):
    criar_primeiro_admin(app_client)
    operador = app_client.post(
        "/api/pessoas",
        json={"nome": "Operador Um", "email": "operador@exemplo.com", "papel": "operador", "senha": SENHA},
    ).json()
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.put(
        f"/api/pessoas/{operador['id']}", json={"nome": "Nome Novo"}
    ).status_code == 200
    assert app_client.put(
        f"/api/pessoas/{operador['id']}", json={"papel": "admin"}
    ).status_code == 403


def test_importar_simula_antes_de_gravar(app_client: TestClient):
    criar_primeiro_admin(app_client)
    lista = [
        {"nome": "Pessoa Um", "email": "pessoa.um@exemplo.com"},
        {"nome": "Pessoa Dois", "email": "pessoa.dois@exemplo.com"},
    ]
    simulado = app_client.post("/api/pessoas/importar", json={"pessoas": lista, "simular": True})
    assert simulado.status_code == 200
    assert len(simulado.json()["novas"]) == 2
    assert len(app_client.get("/api/pessoas").json()["itens"]) == 1
    gravado = app_client.post("/api/pessoas/importar", json={"pessoas": lista, "simular": False})
    assert len(gravado.json()["novas"]) == 2
    assert len(app_client.get("/api/pessoas").json()["itens"]) == 3


def test_importar_nao_sobrescreve_quem_ja_existe(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas/importar",
        json={"pessoas": [{"nome": "Outro nome", "email": "admin@exemplo.com"}], "simular": False},
    )
    assert resposta.status_code == 200
    assert resposta.json()["repetidas"][0]["email"] == "admin@exemplo.com"
    pessoa = app_client.get(
        f"/api/pessoas/{app_client.get('/api/pessoas').json()['itens'][0]['id']}"
    ).json()
    assert pessoa["nome"] == "Admin do time"


def test_importar_relata_item_invalido(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas/importar",
        json={"pessoas": [{"nome": "Sem e-mail", "email": ""}], "simular": True},
    )
    assert resposta.status_code == 200
    assert len(resposta.json()["invalidas"]) == 1


def test_apenas_admin_importa(app_client: TestClient):
    criar_primeiro_admin(app_client)
    app_client.post(
        "/api/pessoas",
        json={"nome": "Operador Um", "email": "operador@exemplo.com", "papel": "operador", "senha": SENHA},
    )
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    resposta = app_client.post("/api/pessoas/importar", json={"pessoas": []})
    assert resposta.status_code == 403
