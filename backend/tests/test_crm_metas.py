from __future__ import annotations

from starlette.testclient import TestClient

from backend.tests.apoio_crm import CHAVE_FICTICIA, criar_pessoa, criar_primeiro_admin, entrar, sair


def _criar_meta(app_client: TestClient, **campos) -> dict:
    corpo = {"titulo": "Meta do mês", "metrica": "manual", "alvo": 100, "periodo": "mes", **campos}
    resposta = app_client.post("/api/metas", json=corpo)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def test_criar_meta_calcula_percentual(app_client: TestClient):
    criar_primeiro_admin(app_client)
    meta = _criar_meta(app_client, valor_atual=25)
    assert meta["percentual"] == 25.0
    assert meta["alvo"] == 100.0


def test_meta_com_alvo_zero_nao_divide_por_zero(app_client: TestClient):
    criar_primeiro_admin(app_client)
    meta = _criar_meta(app_client, alvo=0)
    assert meta["percentual"] is None


def test_metrica_invalida_e_recusada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    assert app_client.post(
        "/api/metas", json={"titulo": "Meta", "metrica": "lucro", "alvo": 10}
    ).status_code == 422


def test_fim_antes_do_inicio_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    assert app_client.post(
        "/api/metas",
        json={"titulo": "Meta", "alvo": 10, "inicio": "2026-05-01", "fim": "2026-04-01"},
    ).status_code == 422


def test_progresso_grava_snapshot_e_atualiza_valor(app_client: TestClient):
    criar_primeiro_admin(app_client)
    meta = _criar_meta(app_client)
    resposta = app_client.post(f"/api/metas/{meta['id']}/progresso", json={"valor": 40})
    assert resposta.status_code == 201
    assert resposta.json()["valor"] == 40.0
    atualizada = app_client.get(f"/api/metas/{meta['id']}").json()
    assert atualizada["valor_atual"] == 40.0
    assert atualizada["percentual"] == 40.0
    historico = app_client.get(f"/api/metas/{meta['id']}/progresso").json()["itens"]
    assert [item["valor"] for item in historico] == [40.0]


def test_progresso_com_credencial_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    meta = _criar_meta(app_client)
    resposta = app_client.post(
        f"/api/metas/{meta['id']}/progresso",
        json={"valor": 10, "observacao": f"login {CHAVE_FICTICIA}"},
    )
    assert resposta.status_code == 422
    assert "credencial" in resposta.json()["detail"].lower()


def test_leitor_nao_lanca_progresso(app_client: TestClient):
    criar_primeiro_admin(app_client)
    leitor = criar_pessoa(app_client, "Leitor Um", "leitor@exemplo.com", papel="leitor")
    meta = _criar_meta(app_client, responsavel_id=leitor["id"])
    sair(app_client)
    entrar(app_client, "leitor@exemplo.com")
    assert app_client.post(
        f"/api/metas/{meta['id']}/progresso", json={"valor": 10}
    ).status_code == 403


def test_meta_de_outra_equipe_nao_aparece(app_client: TestClient):
    criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    _criar_meta(app_client, equipe_id=equipe["id"])
    criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.get("/api/metas").json()["itens"] == []


def test_meta_da_propria_equipe_aparece(app_client: TestClient):
    criar_primeiro_admin(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    app_client.post(f"/api/equipes/{equipe['id']}/membros", json={"pessoa_id": pessoa["id"]})
    _criar_meta(app_client, equipe_id=equipe["id"])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert len(app_client.get("/api/metas").json()["itens"]) == 1


def test_meta_rejeita_valores_invalidos_e_aceita_decimal_em_texto(app_client: TestClient):
    criar_primeiro_admin(app_client)
    for alvo in [None, [], {}, True, "NaN", "1e400", "inválido"]:
        resposta = app_client.post("/api/metas", json={"titulo": "Meta", "alvo": alvo})
        assert resposta.status_code == 422
        assert "alvo" in resposta.json()["detail"].lower()
    meta = _criar_meta(app_client, alvo="12.5")
    assert meta["alvo"] == 12.5
