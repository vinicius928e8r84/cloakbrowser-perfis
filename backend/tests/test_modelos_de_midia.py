import base64
import json

import httpx

from backend import branding_geracao, modelos_da_ia, settings_store, venice


def test_modelos_por_funcao(app_client, monkeypatch):
    dados = {"modelos_ia": {"agente": "gpt-5.4", "respostas": "gpt-5.4-mini"}}
    monkeypatch.setattr(settings_store, "load_settings", lambda: dados.copy())
    monkeypatch.setattr(settings_store, "save_settings", dados.update)
    monkeypatch.setattr(modelos_da_ia, "chave_do_provedor", lambda _: "teste")

    def catalogo(url, **_):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"data": [
            {"id": "gpt-image-2-5-flare", "type": "image", "model_spec": {"name": "GPT Image 2.5 Flare"}},
            {"id": "imagem-inativa", "type": "image", "model_spec": {"offline": True}},
            {"id": "veo", "type": "video"},
            {"id": "llm", "type": "text"},
            {"id": "embed", "type": "embedding"},
        ]})

    monkeypatch.setattr(venice.httpx, "get", catalogo)
    funcoes = app_client.get("/api/modelos").json()
    assert [f["nome"] for f in funcoes] == ["Cérebro", "Aquecimento", "Copys", "Imagem", "Vídeo", "Arquivos"]
    por_id = {f["id"]: f for f in funcoes}
    assert por_id["agente"]["selecionado"] == "gpt-5.4"
    assert por_id["respostas"]["selecionado"] == "gpt-5.4-mini"
    assert [m["id"] for m in por_id["imagem"]["opcoes"] if m["provedor"] == "venice"] == ["venice:gpt-image-2-5-flare"]
    assert [m["id"] for m in por_id["video"]["opcoes"]] == ["venice:veo"]
    assert {m["id"] for m in por_id["arquivos"]["opcoes"]} == {*modelos_da_ia.TEXTO, "venice:llm"}
    rota = "/api/modelos/arquivos"
    assert app_client.put(rota, json={"modelo": "venice:veo"}).status_code == 400
    for modelo in ("deepseek-flash", "venice:llm", None):
        assert app_client.put(rota, json={"modelo": modelo}).json() == {"selecionado": modelo}
        assert modelos_da_ia.escolhas(dados)["arquivos"] == modelo
        assert dados["modelos_ia"]["respostas"] == "gpt-5.4-mini"
    assert app_client.put("/api/modelos/video", json={"modelo": "venice:gpt-image-2-5-flare"}).status_code == 400
    for funcao, modelo in (("video", "venice:veo"), ("imagem", "venice:gpt-image-2-5-flare")):
        assert app_client.put(f"/api/modelos/{funcao}", json={"modelo": modelo}).json() == {"selecionado": modelo}
        assert modelos_da_ia.escolhas(dados)[funcao] == modelo


def test_gerar_png_usa_venice(monkeypatch):
    imagem = b"\x89PNG\r\n\x1a\n"
    modelo = "gpt-image-2-5-flare"
    client = httpx.Client

    def responder(pedido):
        assert str(pedido.url) == venice.BASE_URL + "/images/generations"
        assert pedido.headers["Authorization"] == "Bearer teste"
        assert json.loads(pedido.content) == {
            "model": modelo, "prompt": "Capa", "n": 1, "size": "1024x1536",
            "output_format": "png", "quality": "medium",
        }
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(imagem).decode()}]})

    monkeypatch.setattr(branding_geracao.httpx, "Client", lambda **_: client(transport=httpx.MockTransport(responder)))
    assert branding_geracao.gerar_png("Capa", "1024x1536", configuracao=("teste", modelo, "venice"), qualidade="medium") == (imagem, modelo)
