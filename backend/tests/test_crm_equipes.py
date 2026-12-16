from __future__ import annotations

from starlette.testclient import TestClient

from backend.tests.apoio_crm import SENHA, amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar, sair


def test_criar_equipe_e_listar(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post("/api/equipes", json={"nome": "Equipe Alfa", "descricao": "Loja"})
    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "Equipe Alfa"
    itens = app_client.get("/api/equipes").json()["itens"]
    assert [item["nome"] for item in itens] == ["Equipe Alfa"]


def test_nome_de_equipe_repetido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    app_client.post("/api/equipes", json={"nome": "Equipe Alfa"})
    assert app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).status_code == 409


def test_adicionar_e_remover_membro(app_client: TestClient):
    admin = criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    amizade_aceita(admin, pessoa)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    entrada = app_client.post(
        f"/api/equipes/{equipe['id']}/membros", json={"pessoa_id": pessoa["id"], "papel": "membro"}
    )
    assert entrada.status_code == 201
    assert entrada.json()["membros"][0]["id"] == pessoa["id"]
    assert app_client.delete(
        f"/api/equipes/{equipe['id']}/membros/{pessoa['id']}"
    ).status_code == 200
    assert app_client.get(f"/api/equipes/{equipe['id']}/membros").json()["itens"] == []


def test_equipe_com_tarefa_aberta_nao_e_apagada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    app_client.post("/api/tarefas", json={"titulo": "Primeira tarefa", "equipe_id": equipe["id"]})
    assert app_client.delete(f"/api/equipes/{equipe['id']}").status_code == 409


def test_equipe_sem_tarefa_aberta_e_apagada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    assert app_client.delete(f"/api/equipes/{equipe['id']}").status_code == 200
    assert app_client.get("/api/equipes").json()["itens"] == []


def test_operador_nao_cria_equipe(app_client: TestClient):
    criar_primeiro_admin(app_client)
    criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.post("/api/equipes", json={"nome": "Equipe Beta"}).status_code == 403


def test_membro_de_equipe_inexistente_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    resposta = app_client.post(
        f"/api/equipes/{equipe['id']}/membros",
        json={"pessoa_id": "pessoa-que-nao-existe", "papel": "membro"},
    )
    assert resposta.status_code == 404


def test_senha_da_pessoa_nao_aparece_na_equipe(app_client: TestClient):
    admin = criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com", senha=SENHA)
    amizade_aceita(admin, pessoa)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    app_client.post(
        f"/api/equipes/{equipe['id']}/membros", json={"pessoa_id": pessoa["id"]}
    )
    membros = app_client.get(f"/api/equipes/{equipe['id']}/membros").json()["itens"]
    assert "senha_hash" not in membros[0]
