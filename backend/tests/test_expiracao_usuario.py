import pytest

from backend import chaveiro


@pytest.fixture
def cliente_expiracao(app_client, monkeypatch):
    monkeypatch.setattr(app_client._transport, "client", ("127.0.0.1", 50000))
    guardado = {}
    monkeypatch.setattr(chaveiro, "gravar_segredo", lambda servico, conta, valor, descricao: guardado.update({conta: valor}))
    monkeypatch.setattr(chaveiro, "ler_segredo", lambda servico, conta, descricao: guardado.get(conta))
    return app_client


def test_data_expiracao_persiste_e_pode_ser_limpa(cliente_expiracao):
    c = cliente_expiracao
    criado = c.post("/api/profiles", json={"name": "Expiração de teste"})
    assert criado.status_code == 201
    rota = f"/api/profiles/{criado.json()['id']}/user-info"
    assert c.get(rota).json()["expiration"] == ""
    dados = {"first_name": "Teste", "expiration": "2032-02-29", "documentos_procurados": {"ssn": True}}
    assert c.put(rota, json=dados).status_code == 200
    salvo = c.get(rota).json()
    assert salvo["expiration"] == "2032-02-29"
    assert salvo["first_name"] == "Teste"
    assert salvo["documentos_procurados"] == {"ssn": True}
    salvo["expiration"] = ""
    assert c.put(rota, json=salvo).status_code == 200
    assert c.get(rota).json()["expiration"] == ""


@pytest.mark.parametrize("valor", ["2031-02-29", "31/12/2030", "sem data", "2030-12-31T12:30:00"])
def test_expiracao_rejeita_valor_que_nao_seja_data_iso(cliente_expiracao, valor):
    c = cliente_expiracao
    criado = c.post("/api/profiles", json={"name": "Validação de data"})
    assert criado.status_code == 201
    rota = f"/api/profiles/{criado.json()['id']}/user-info"
    assert c.put(rota, json={"expiration": valor}).status_code == 422
