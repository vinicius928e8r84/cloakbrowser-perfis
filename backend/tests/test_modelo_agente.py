from backend import modelos_da_ia, settings_store


def test_agente_salva_modelo_sem_alterar_as_outras_funcoes(app_client, monkeypatch):
    dados = {"modelos_ia": {"respostas": "gpt-5.4"}}
    monkeypatch.setattr(settings_store, "load_settings", lambda: dados.copy())
    monkeypatch.setattr(settings_store, "save_settings", dados.update)
    monkeypatch.setattr(modelos_da_ia, "chave_do_provedor", lambda _: None)

    def agente():
        return next(f for f in app_client.get("/api/modelos").json() if f["id"] == "agente")

    assert agente()["nome"] == "Cérebro"
    assert agente()["selecionado"] is None
    assert {o["id"] for o in agente()["opcoes"]} == set(modelos_da_ia.TEXTO)
    assert app_client.put("/api/modelos/agente", json={"modelo": "gpt-image-2.6-flare"}).status_code == 400
    assert app_client.put("/api/modelos/agente", json={"modelo": "claude-sonnet-5-5"}).json() == {
        "selecionado": "claude-sonnet-5-5",
    }
    assert agente()["selecionado"] == "claude-sonnet-5-5"
    assert dados["modelos_ia"]["respostas"] == "gpt-5.4"
    assert app_client.put("/api/modelos/agente", json={"modelo": None}).json() == {"selecionado": None}
    assert agente()["selecionado"] is None
