from backend import database, equipes, pessoas
from backend.tests.apoio_crm import SENHA, entrar


def test_criacao_e_copia_exigem_destino_valido(app_client):
    def estado():
        return app_client.get("/api/grupos").json()

    grupos = estado()
    grupos["dados"]["groups"].append("Equipe")
    assert app_client.put("/api/grupos", json=grupos).status_code == 422
    grupos["dados"]["subdivisions"]["Equipe"] = ["Sul"]
    assert app_client.put("/api/grupos", json=grupos).is_success
    dados = {"name": "Perfil", "grupo": "Equipe", "proxy": "http://127.0.0.1:9000"}
    assert app_client.post("/api/profiles", json={**dados, "subdivisao": "Ausente"}).status_code == 422
    assert app_client.post("/api/profiles", json=dados).status_code == 422
    assert database.list_profiles() == []
    database.init_db()
    resposta = app_client.post("/api/profiles", json={**dados, "name": "Perfil Sul", "subdivisao": "Sul"})
    assert resposta.status_code == 201, resposta.text
    pid = resposta.json()["id"]
    copia = app_client.post(f"/api/profiles/{pid}/duplicate").json()["id"]
    salvo = estado()
    assert salvo["dados"]["subdivisionMembership"] == {pid: "Sul", copia: "Sul"}
    assert salvo["dados"]["membership"][pid] == "Equipe"
    assert app_client.put("/api/grupos", json=salvo).is_success
    salvo = estado()
    salvo["dados"]["subdivisionMembership"][pid] = "Ausente"
    assert app_client.put("/api/grupos", json=salvo).status_code == 422
    salvo["dados"]["subdivisionMembership"][pid] = None
    assert app_client.put("/api/grupos", json=salvo).status_code == 422
    assert estado()["dados"]["subdivisionMembership"][pid] == "Sul"


def test_gestor_plus_so_move_perfil_para_subdivisao(app_client):
    with database.get_db() as conn, conn:
        gestor = pessoas.criar(conn, "Gestor", "gestor@example.test", papel="plus", senha=SENHA)
        equipe = equipes.criar(conn, "Equipe", primeira="Sul")
        equipes.adicionar_membro(conn, equipe["id"], gestor["id"], "dono")
    perfil = database.create_profile("Perfil", grupo="Equipe", subdivisao="Sul")["id"]
    assert entrar(app_client, "gestor@example.test").is_success
    destino = {"profile_id": perfil, "grupo": "Equipe"}
    assert app_client.post("/api/grupos/mover-perfil", json=destino).status_code == 422
    assert app_client.post("/api/grupos/mover-perfil", json={**destino, "subgrupo": "Sul"}).is_success


def test_migra_somente_perfis_sem_subdivisao(tmp_db):
    perfil = database.create_profile("Anterior")["id"]
    outro = database.create_profile("Na pasta")["id"]
    with database.get_db() as conn, conn:
        conn.execute("PRAGMA user_version = 1")
        conn.execute("UPDATE profile_groups SET subdivisao=NULL WHERE profile_id=?", (perfil,))
    database.init_db()
    database.init_db()
    with database.get_db() as conn:
        assert dict(conn.execute("SELECT profile_id, subdivisao FROM profile_groups")) == {
            perfil: "Perfis existentes", outro: "Principal",
        }
