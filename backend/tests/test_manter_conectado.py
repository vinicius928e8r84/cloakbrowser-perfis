import pytest

from backend import sessoes
from backend.tests.apoio_crm import SENHA, criar_primeiro_admin, sair


@pytest.mark.parametrize("opcao", [{}, {"manter_conectado": False}, {"manter_conectado": True}])
def test_preferencia_define_a_duracao_da_sessao_nativa(app_client, monkeypatch, opcao):
    monkeypatch.setenv("CLOAKBROWSER_MANAGER_RUNTIME", "native")
    criar_primeiro_admin(app_client)
    sair(app_client)
    login = app_client.post("/api/sessao", json={"email": "admin@exemplo.com", "senha": SENHA, **opcao})
    assert login.status_code == 200
    persistente = opcao.get("manter_conectado", False)
    cookie = login.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert ("Max-Age=2592000" in cookie) is persistente
    assert app_client.get("/api/auth/status").json()["conta_obrigatoria"] is False

    monkeypatch.setattr(sessoes, "_CHAVE_DA_EXECUCAO", b"nova execucao")
    assert app_client.get("/api/auth/status").json()["conta_obrigatoria"] is not persistente
    assert app_client.get("/api/profiles").status_code == (200 if persistente else 401)
