import pytest

from backend.tests.apoio_crm import SENHA, criar_primeiro_admin, criar_pessoa, entrar


@pytest.mark.parametrize("ator,alvo,permitido", [
    ("fundador", "fundador", False), ("fundador", "admin", True),
    ("admin", "fundador", False), ("admin", "admin", False), ("admin", "operador", True),
])
def test_gerir_conta(app_client, ator, alvo, permitido):
    criar_primeiro_admin(app_client)
    agente = criar_pessoa(app_client, "Agente", "agente@example.com", ator)
    destino = criar_pessoa(app_client, "Destino", "destino@example.com", alvo)
    entrar(app_client, agente["email"])
    url = "/api/pessoas/" + destino["id"]
    esperado = 200 if permitido else 403
    assert app_client.put(url, json={"nome":"Novo"}).status_code == esperado
    assert app_client.post(url + "/senha", json={"senha": SENHA}).status_code == esperado
    assert app_client.post("/api/convidados/excluir-cadastro", json={"email":destino["email"]}).status_code == esperado


def test_pro_nao_cria_conta_e_admin_pode_convidar_usuario(app_client):
    criar_primeiro_admin(app_client)
    admin = criar_pessoa(app_client, "Admin", "a@example.com", "admin")
    entrar(app_client, admin["email"])
    dados = {"nome":"Convidado", "email":"convite@example.com", "papel":"fundador"}
    rota = "/api/convidados/privilegiados"
    assert app_client.post(rota, json=dados).status_code == 403
    dados["papel"] = "admin"
    assert app_client.post(rota, json=dados).status_code == 403
    assert app_client.post("/api/pessoas", json=dados).status_code == 403
    assert app_client.put("/api/pessoas/"+admin["id"], json={"papel":"fundador"}).status_code == 403
    entrar(app_client, "admin@exemplo.com")
    convite = app_client.post(rota, json=dados)
    assert convite.status_code == 201
    aceite = dict(email=dados["email"], senha=SENHA, codigo=convite.json()["codigo"])
    resposta = app_client.post(rota+"/aceitar", json=aceite)
    assert resposta.status_code == 201
    assert resposta.json()["papel"] == "admin"
    assert app_client.post(rota+"/aceitar", json=aceite).status_code == 422
