import pytest

from backend import chaveiro


def test_buscas_sao_salvas_e_lidas_sem_inventar_dados(app_client, monkeypatch):
    monkeypatch.setattr(app_client._transport, "client", ("127.0.0.1", 50000))
    guardado = {}
    monkeypatch.setattr(chaveiro, "gravar_segredo", lambda servico, conta, valor, descricao: guardado.update({conta: valor}))
    monkeypatch.setattr(chaveiro, "ler_segredo", lambda servico, conta, descricao: guardado.get(conta))
    criado = app_client.post("/api/profiles", json={"name": "Estado da procura"})
    assert criado.status_code == 201
    rota = f"/api/profiles/{criado.json()['id']}/user-info"
    inicial = app_client.get(rota)
    assert inicial.status_code == 200
    assert inicial.json()["documentos_procurados"] == {}
    dados = {"first_name": "Teste", "documentos_procurados": {"ssn": True, "ein": False}}
    assert app_client.put(rota, json=dados).status_code == 200
    salvo = app_client.get(rota).json()
    assert salvo["documentos_procurados"] == {"ssn": True, "ein": False}
    assert salvo["ssn"] == salvo["ein"] == ""
    assert salvo["first_name"] == "Teste"
    salvo["documentos_procurados"] = {"ssn": False, "ein": True}
    assert app_client.put(rota, json=salvo).status_code == 200
    assert app_client.get(rota).json()["documentos_procurados"] == {"ssn": False, "ein": True}


@pytest.mark.parametrize("campo", ["outro", "SSN"])
def test_procura_rejeita_documento_desconhecido(app_client, campo):
    criado = app_client.post("/api/profiles", json={"name": "Documento desconhecido"})
    assert criado.status_code == 201
    rota = f"/api/profiles/{criado.json()['id']}/user-info"
    assert app_client.put(rota, json={"documentos_procurados": {campo: True}}).status_code == 422
