from backend import database, main
from backend.tests.apoio_crm import criar_pessoa, criar_primeiro_admin, entrar

EMISSAO = "/api/publica/token"
PERFIS = "/cloud-api/v1/perfis"


def test_emissao_rotacao_e_leitura_dos_perfis_visiveis(app_client):
    c = app_client
    fundador = criar_primeiro_admin(c)
    pro = criar_pessoa(c, "Pro", "pro@example.test", "admin")
    visivel = database.create_profile("Visível", titular_pessoal=pro["id"])
    database.create_profile("Privado", titular_pessoal=fundador["id"])
    assert entrar(c, pro["email"]).is_success
    primeira = c.post(EMISSAO)
    assert primeira.status_code == 201
    assert primeira.headers["cache-control"] == "no-store"
    antigo = primeira.json()["token"]
    novo = c.post(EMISSAO).json()["token"]
    assert antigo != novo
    c.cookies.clear()
    assert c.get(PERFIS).status_code == 401
    assert c.get(PERFIS, headers={"Authorization": f"Bearer {antigo}"}).status_code == 401
    cabecalho = {"Authorization": f"Bearer {novo}"}
    assert c.get(PERFIS, headers=cabecalho).json() == [{"id": visivel["id"], "name": "Visível"}]
    assert c.post(EMISSAO, headers=cabecalho).status_code == 401
    with database.get_db() as conn, conn:
        assert conn.execute("SELECT token_hash FROM cloud_api_tokens").fetchone()[0] != novo
        conn.execute("UPDATE people SET papel='plus' WHERE id=?", (pro["id"],))
    assert c.get(PERFIS, headers=cabecalho).status_code == 403
    assert entrar(c, pro["email"]).is_success
    assert c.post(EMISSAO).status_code == 403
    with database.get_db() as conn, conn:
        conn.execute("UPDATE people SET ativo=0 WHERE id=?", (pro["id"],))
    assert c.get(PERFIS, headers=cabecalho).status_code == 401


def test_token_cloud_funciona_com_autenticacao_da_maquina(app_client, monkeypatch):
    c = app_client
    criar_primeiro_admin(c)
    token = c.post(EMISSAO).json()["token"]
    c.cookies.clear()
    monkeypatch.setattr(main, "AUTH_TOKEN", "token-de-teste")
    cabecalho = {"Authorization": f"Bearer {token}"}
    assert c.get(PERFIS, headers=cabecalho).json() == []
    assert c.get("/api/profiles", headers=cabecalho).status_code == 401
    assert c.get(PERFIS, headers={"Authorization": "Bearer token-de-teste"}).status_code == 401
