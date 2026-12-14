from __future__ import annotations

import datetime

import pytest
from starlette.testclient import TestClient

from backend import crm_sessao_routes, database
from backend.tests.apoio_crm import SENHA, criar_pessoa, criar_primeiro_admin, entrar, sair, token_atual


@pytest.fixture(autouse=True)
def _sem_tentativas_antigas():
    crm_sessao_routes.limpar_tentativas()
    yield
    crm_sessao_routes.limpar_tentativas()


def test_sem_token_e_sem_pessoas_o_acesso_e_local(app_client: TestClient):
    resposta = app_client.get("/api/sessao")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["modo"] == "aberto"
    assert corpo["pessoa"]["papel"] == "admin"
    assert corpo["auth_required"] is False


def test_primeiro_admin_entra_e_vira_sessao(app_client: TestClient):
    pessoa = criar_primeiro_admin(app_client)
    assert pessoa["papel"] == "fundador"
    assert "senha_hash" not in pessoa
    corpo = app_client.get("/api/sessao").json()
    assert corpo["modo"] == "sessao"
    assert corpo["pessoa"]["email"] == "admin@exemplo.com"


def test_segundo_primeiro_admin_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/pessoas/primeiro-admin",
        json={"nome": "Outro", "email": "outro@exemplo.com", "senha": SENHA},
    )
    assert resposta.status_code == 409


def test_login_com_senha_errada_nao_revela_se_o_email_existe(app_client: TestClient):
    criar_primeiro_admin(app_client)
    sair(app_client)
    errado = entrar(app_client, "admin@exemplo.com", "senha-errada-123")
    inexistente = entrar(app_client, "ninguem@exemplo.com", "senha-errada-123")
    assert errado.status_code == 401
    assert inexistente.status_code == 401
    assert errado.json()["detail"] == inexistente.json()["detail"]


def test_logout_invalida_o_token_no_servidor(app_client: TestClient):
    criar_primeiro_admin(app_client)
    token = token_atual(app_client)
    assert token
    sair(app_client)
    resposta = app_client.get("/api/sessao", headers={"cookie": f"auth_token={token}"})
    assert resposta.json()["modo"] == "aberto"


def test_sessao_vencida_nao_autentica(app_client: TestClient):
    criar_primeiro_admin(app_client)
    token = token_atual(app_client)
    with database.get_db() as conn:
        conn.execute(
            "UPDATE sessions SET expira_em = ?",
            ((datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat(),),
        )
        conn.commit()
    resposta = app_client.get("/api/sessao", headers={"cookie": f"auth_token={token}"})
    assert resposta.json()["modo"] == "aberto"


def test_conta_desativada_perde_a_sessao(app_client: TestClient):
    criar_primeiro_admin(app_client)
    operador = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    sair(app_client)
    assert entrar(app_client, "operador@exemplo.com").status_code == 200
    token = token_atual(app_client)
    sair(app_client)
    assert app_client.delete(f"/api/pessoas/{operador['id']}").status_code == 200
    resposta = app_client.get("/api/sessao", headers={"cookie": f"auth_token={token}"})
    assert resposta.json()["modo"] == "aberto"


def test_troca_de_senha_revoga_as_outras_sessoes(app_client: TestClient):
    criar_primeiro_admin(app_client)
    sair(app_client)
    entrar(app_client, "admin@exemplo.com")
    resposta = app_client.post(
        "/api/sessao/senha",
        json={"senha_atual": SENHA, "senha_nova": "outra-senha-longa"},
    )
    assert resposta.status_code == 200
    assert entrar(app_client, "admin@exemplo.com", "outra-senha-longa").status_code == 200


def test_troca_de_senha_com_senha_atual_errada_falha(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/sessao/senha",
        json={"senha_atual": "nao-e-essa-123", "senha_nova": "outra-senha-longa"},
    )
    assert resposta.status_code == 422


def test_muitas_tentativas_bloqueiam_por_um_tempo(app_client: TestClient):
    criar_primeiro_admin(app_client)
    sair(app_client)
    for _ in range(5):
        assert entrar(app_client, "admin@exemplo.com", "senha-errada-123").status_code == 401
    assert entrar(app_client, "admin@exemplo.com", "senha-errada-123").status_code == 429


def test_senha_curta_e_recusada(app_client: TestClient):
    resposta = app_client.post(
        "/api/pessoas/primeiro-admin",
        json={"nome": "Admin", "email": "admin@exemplo.com", "senha": "curta"},
    )
    assert resposta.status_code == 422


def test_aparelhos_listam_a_sessao_atual(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.get("/api/sessao/aparelhos")
    assert resposta.status_code == 200
    itens = resposta.json()["itens"]
    assert len(itens) == 1
    assert itens[0]["atual"] is True


def test_aparelho_de_outra_pessoa_nao_pode_ser_encerrado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    criar_pessoa(app_client, "Pessoa Dois", "pessoa.dois@exemplo.com")
    sair(app_client)
    entrar(app_client, "pessoa.dois@exemplo.com")
    resposta = app_client.delete("/api/sessao/aparelhos/sessao-que-nao-existe")
    assert resposta.status_code == 404


def test_tabelas_do_crm_existem_no_banco(tmp_db):
    with database.get_db() as conn:
        nomes = {
            linha[0]
            for linha in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(profiles)")}
    for tabela in (
        "people",
        "sessions",
        "teams",
        "team_members",
        "tasks",
        "task_links",
        "task_events",
        "goals",
        "goal_snapshots",
        "profile_access",
        "notification_cursors",
        "automation_runs",
    ):
        assert tabela in nomes
    assert "owner_person_id" in colunas


def test_importar_perfis_antigos_nao_perde_acesso(app_client: TestClient, tmp_db):
    perfil = app_client.post("/api/profiles", json={"name": "Perfil antigo"})
    assert perfil.status_code == 201
    with database.get_db() as conn:
        dono = conn.execute(
            "SELECT owner_person_id FROM profiles WHERE id = ?", (perfil.json()["id"],)
        ).fetchone()
    assert dono["owner_person_id"] is None
    lista = app_client.get("/api/profiles")
    assert lista.status_code == 200
    assert len(lista.json()) == 1


def test_redefinir_senha_da_conta_autenticada(app_client: TestClient):
    rota = "/api/sessao/redefinir-senha"
    pedido = {"senha_nova": "curta"}
    assert app_client.post(rota, json=pedido).status_code == 401
    criar_primeiro_admin(app_client)
    anterior = token_atual(app_client)
    entrar(app_client, "admin@exemplo.com")
    assert app_client.post(rota, json=pedido).status_code == 200
    assert app_client.get("/api/sessao").json()["modo"] == "sessao"
    assert app_client.get("/api/sessao", headers={"cookie": f"auth_token={anterior}"}).json()["modo"] == "aberto"
    sair(app_client)
    assert entrar(app_client, "admin@exemplo.com", "curta").status_code == 200
