from backend import database
from backend.tests.apoio_crm import amizade_aceita, criar_pessoa, criar_primeiro_admin


def test_acoes_da_pasta(app_client):
    c = app_client
    admin = criar_primeiro_admin(c)
    pessoa = criar_pessoa(c, "Membro", "membro@example.test")
    amizade_aceita(admin, pessoa)
    pid = database.create_profile("Perfil de teste")["id"]
    foto = c.get("/api/grupos").json()
    dados = foto["dados"]
    dados["subdivisions"]["Geral"] = ["Origem", "Destino"]
    tag = {"tag": "Revisar", "color": "#0672ea"}
    dados["tagsPastas"]["Geral"] = {"Origem": [tag]}
    dados["membership"][pid] = "Geral"
    dados["subdivisionMembership"][pid] = "Origem"
    assert c.put("/api/grupos", json=foto).is_success

    def acao(grupo, sub, tipo, **campos):
        versao = c.get("/api/grupos").json()["versao"]
        return c.post("/api/grupos/acao", json=dict(versao=versao, grupo=grupo, sub=sub, acao=tipo, **campos))

    for sub in (None, "Origem", "Destino"):
        assert c.post("/api/grupos/membros", json=dict(grupo="Geral", subgrupo=sub, pessoa_id=pessoa["id"])).is_success
    assert acao("Geral", None, "editar", nome="Equipe").is_success
    r = acao("Equipe", "Origem", "editar", nome="Norte")
    assert r.is_success, r.text
    d = r.json()["dados"]
    assert "Geral" not in d["groups"]
    assert d["membership"][pid] == "Equipe"
    assert d["subdivisionMembership"][pid] == "Norte"
    assert d["tagsPastas"] == {"Equipe": {"Norte": [tag]}}
    assert set(d["members"]["Equipe"][0]["subgrupos"]) == {"Norte", "Destino"}
    for sub in (None, "Norte"):
        r = acao("Equipe", sub, "remover", email=pessoa["email"])
        assert r.is_success
    membro = r.json()["dados"]["members"]["Equipe"][0]
    assert membro["subgrupos"] == ["Destino"] and not membro["raiz"]
    assert acao("Equipe", "Norte", "excluir").status_code == 422
    d = acao("Equipe", "Norte", "excluir", destino=["Equipe", "Destino"]).json()["dados"]
    assert d["subdivisionMembership"][pid] == "Destino"
    assert d["tagsPastas"] == {}
    foto = c.get("/api/grupos").json()
    foto["dados"]["groups"].append("Recepção")
    foto["dados"]["subdivisions"]["Recepção"] = ["Perfis"]
    assert c.put("/api/grupos", json=foto).is_success
    d = acao("Equipe", None, "excluir", destino=["Recepção", "Perfis"]).json()["dados"]
    assert "Equipe" not in d["groups"] and d["membership"][pid] == "Recepção"
    assert acao("Pessoal", "Principal", "excluir").status_code == 422
