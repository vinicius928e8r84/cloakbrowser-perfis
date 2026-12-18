import json

import httpx

from backend import branding_geracao, gostos_ia, modelos_da_ia, settings_store, venice


def test_catalogo_e_escolha_da_venice(app_client, monkeypatch):
    dados = {}
    chave = "chave-de-teste"
    monkeypatch.setattr(settings_store, "load_settings", lambda: dados.copy())
    monkeypatch.setattr(settings_store, "save_settings", dados.update)
    monkeypatch.setattr(modelos_da_ia.chaveiro, "ler_segredo", lambda _servico, conta, _desc: chave if conta == "venice" else None)

    def catalogo(url, *, params, headers, timeout):
        assert url == venice.BASE_URL + "/models"
        assert params == {"type": "all"}
        assert headers == {"Authorization": f"Bearer {chave}"}
        return httpx.Response(200, request=httpx.Request("GET", url), json={"data": [
            {"id": "gpt-5.4", "type": "text", "model_spec": {"name": "GPT 5.4 via Venice"}},
            {"id": "imagem", "type": "inpaint"},
            {"id": "aposentado", "type": "text", "model_spec": {"offline": True}},
        ]})

    monkeypatch.setattr(venice.httpx, "get", catalogo)
    funcoes = {funcao["id"]: funcao for funcao in app_client.get("/api/modelos").json()}
    modelo = "venice:gpt-5.4"
    assert {"id": modelo, "nome": "GPT 5.4 via Venice", "provedor": "venice"} in funcoes["respostas"]["opcoes"]
    assert "aquecimento" not in funcoes
    assert {opcao["id"] for opcao in funcoes["agente"]["opcoes"] if opcao["provedor"] == "venice"} == {modelo}
    assert any(opcao["id"] == modelo for opcao in funcoes["agente"]["opcoes"])
    assert app_client.put("/api/modelos/agente", json={"modelo": modelo}).json() == {"selecionado": modelo}
    assert modelos_da_ia.escolhas(dados)["agente"] == modelo
    assert all(opcao["provedor"] != "venice" for opcao in funcoes["imagem"]["opcoes"])
    assert app_client.put("/api/modelos/imagem", json={"modelo": modelo}).status_code == 400
    assert app_client.put("/api/modelos/respostas", json={"modelo": "venice:ausente"}).status_code == 400
    assert app_client.put("/api/modelos/respostas", json={"modelo": modelo}).json() == {"selecionado": modelo}
    assert branding_geracao._configuracao("respostas") == (chave, "gpt-5.4", "venice")

    def fora_do_ar(*_args, **_kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(venice.httpx, "get", fora_do_ar)
    respostas = next(f for f in app_client.get("/api/modelos").json() if f["id"] == "respostas")
    assert respostas["selecionado"] == modelo
    assert respostas["aviso"]
    assert any(opcao["id"] == "gpt-5.4" for opcao in respostas["opcoes"])


def test_venice_responde_via_chat_completions(monkeypatch):
    def responder(pedido):
        assert str(pedido.url) == venice.BASE_URL + "/chat/completions"
        assert pedido.headers["Authorization"] == "Bearer chave-de-teste"
        corpo = json.loads(pedido.content)
        assert corpo["model"] == "venice-uncensored-1-2"
        assert corpo["messages"][0]["role"] == "system"
        assert corpo["max_tokens"] == 300
        assert corpo["venice_parameters"]["include_venice_system_prompt"] is False
        assert "thinking" not in corpo
        return httpx.Response(200, json={"choices": [{"message": {
            "content": '{"gostos": ["música"], "cidade": null}',
        }}]})

    monkeypatch.setattr(gostos_ia, "criar_cliente", lambda: httpx.Client(transport=httpx.MockTransport(responder)))
    assert gostos_ia.descobrir(
        "chave-de-teste", {}, ("música",), modelo="venice-uncensored-1-2", provedor="venice",
    ) == {"gostos": ["música"], "cidade": None}
