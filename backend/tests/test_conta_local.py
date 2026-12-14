import pytest

from backend import database
from backend.tests.apoio_crm import SENHA, criar_tarefa, entrar, sair

CONTA = {"nome": "Responsável", "email": "admin@example.test", "senha": SENHA}


@pytest.fixture
def painel_local(app_client, native_runtime):
    from starlette.testclient import TestClient

    return TestClient(
        app_client.app, base_url="http://localhost", client=("127.0.0.1", 50000),
        headers={"Origin": "http://localhost"},
    )


def test_unifica_perfis_e_tarefa_e_passa_a_exigir_login(painel_local):
    c = painel_local
    assert c.get("/api/sessao").json()["pode_unificar_local"]
    geral = database.create_profile(name="Perfil antigo", fingerprint_seed=12345)["id"]
    criado = c.post("/api/profiles", json={"name": "Perfil pessoal"})
    assert criado.status_code == 201, criado.text
    pessoal = criado.json()["id"]
    tarefa = criar_tarefa(c, "Tarefa anterior")
    with database.get_db() as conn:
        antes = dict(conn.execute("SELECT id, user_data_dir FROM profiles"))
        assert conn.execute("SELECT pessoa_id FROM personal_profiles WHERE profile_id=?", (pessoal,)).fetchone()[0] == "aberto"

    rota = "/api/pessoas/primeiro-admin"
    assert c.post(rota, json={**CONTA, "senha": "curta"}).status_code == 422
    assert c.get(f"/api/profiles/{pessoal}").is_success
    resposta = c.post(rota, json=CONTA)
    assert resposta.status_code == 201, resposta.text
    pessoa = resposta.json()["pessoa"]
    assert pessoa["papel"] == "fundador"
    with database.get_db() as conn:
        assert dict(conn.execute("SELECT id, user_data_dir FROM profiles")) == antes
        assert dict(conn.execute("SELECT id, owner_person_id FROM profiles")) == {
            geral: pessoa["id"], pessoal: pessoa["id"],
        }
        assert conn.execute("SELECT pessoa_id FROM personal_profiles").fetchone()[0] == pessoa["id"]

    assert c.get(f"/api/profiles/{pessoal}").is_success
    assert c.get(f"/api/tarefas/{tarefa['id']}").json()["criado_por"] == pessoa["id"]
    sair(c)
    assert c.get("/api/auth/status").json()["conta_obrigatoria"]
    assert c.get("/api/profiles").status_code == 401
    assert c.get("/api/grupos").status_code == 401
    assert c.post(rota, json=CONTA).status_code == 409
    assert entrar(c, CONTA["email"], "senha-errada").status_code == 401
    assert entrar(c, CONTA["email"]).is_success
    assert not c.get("/api/auth/status").json()["conta_obrigatoria"]
    assert c.get(f"/api/profiles/{pessoal}").is_success


def test_cadastro_local_exige_a_origem_do_painel(painel_local):
    resposta = painel_local.post(
        "/api/pessoas/primeiro-admin", json=CONTA, headers={"Origin": "http://example.test"},
    )
    assert resposta.status_code == 403
    assert painel_local.get("/api/sessao").json()["pode_unificar_local"]
    assert painel_local.get("/api/pessoas").json()["itens"] == []
