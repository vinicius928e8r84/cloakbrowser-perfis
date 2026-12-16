from backend import database
from backend.tests.apoio_crm import amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar, sair


def test_pasta_privada_e_compartilhamento_individual(app_client):
    c = app_client
    admin = criar_primeiro_admin(c)
    oper = criar_pessoa(c, "Essencial", "oper@example.test", "essencial")
    amizade_aceita(admin, oper)
    def entrar_com(u):
        sair(c)
        assert entrar(c, u["email"]).is_success
    def pasta():
        dados = c.get("/api/grupos").json()["dados"]
        assert dados["groups"] == []
        return set(dados["ownedPersonalProfiles"])
    def novo(nome):
        r = c.post("/api/profiles", json={"name": nome,
                                          "proxy": "http://127.0.0.1:9000"})
        assert r.status_code == 201, r.text
        return r.json()["id"]
    entrar_com(oper)
    assert pasta() == set()
    um, dois = novo("Um"), novo("Dois")
    database.init_db()
    assert pasta() == {um, dois}
    entrar_com(admin)
    assert pasta() == set()
    assert c.get(f"/api/profiles/{um}").status_code == 403
    assert not c.get("/api/profiles").json()
    tres = novo("Três")
    entrar_com(oper)
    assert c.get(f"/api/profiles/{tres}").status_code == 403
    assert c.post(f"/api/profiles/{um}/acesso", json={"pessoa_id": admin["id"], "nivel": "ver"}).status_code == 201
    entrar_com(admin)
    assert pasta() == {tres}
    assert {p["id"] for p in c.get("/api/profiles").json()} == {um, tres}
    assert c.get(f"/api/profiles/{um}").is_success
    assert c.get(f"/api/profiles/{dois}").status_code == 403
    entrar_com(oper)
    assert c.delete(f"/api/profiles/{um}/acesso/{admin['id']}").is_success
    entrar_com(admin)
    assert c.get(f"/api/profiles/{um}").status_code == 403

    assert c.post("/api/grupos", json={"nome":"Equipe","primeira":"Divisão"}).status_code == 201
    assert c.post("/api/grupos/membros", json={"grupo":"Equipe","pessoa_id":oper["id"]}).is_success
    entrar_com(oper)
    url = f"/api/profiles/{um}/acesso-grupo"
    resposta = c.put(url, json={"grupo":"Equipe","nivel":"ver"})
    assert resposta.is_success, resposta.text
    equipe = resposta.json()["grupos"][0]["id"]
    entrar_com(admin)
    assert c.get(f"/api/profiles/{um}").is_success
    assert c.get(f"/api/profiles/{dois}").status_code == 403
    assert um in c.get("/api/grupos").json()["dados"]["sharedPersonalProfiles"]
    entrar_com(oper)
    assert c.put(url, json={"equipe_id":equipe,"revogar":True}).is_success
    entrar_com(admin)
    assert c.get(f"/api/profiles/{um}").status_code == 403
