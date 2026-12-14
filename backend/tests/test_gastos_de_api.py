import httpx
import pytest

from backend import aquecimento, branding_geracao, gastos_de_api, gostos_ia
from backend.tests.apoio_crm import (
    criar_perfil,
    criar_pessoa,
    criar_primeiro_admin,
    entrar,
)


def test_faturamento_exibe_admin_e_custos_separados_por_conta(app_client, monkeypatch):
    c = app_client
    admin = criar_primeiro_admin(c)
    usuario = criar_pessoa(c, "Usuário", "usuario@example.test", "plus")
    membro = criar_pessoa(c, "Membro", "membro@example.test", "operador")
    rota = "/api/faturamento/gastos-apis"
    assert c.get("/api/faturamento").json()["admin"] is True
    assert c.get(rota).json() == []
    assert c.get(rota).headers["cache-control"] == "no-store"
    perfil = criar_perfil(c, "Perfil")

    async def aquecer(_):
        gostos_ia._texto_da_resposta(httpx.Response(200, json={
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 100_000, "completion_tokens": 10_000,
                      "prompt_tokens_details": {"cached_tokens": 20_000}},
        }), "openai", "gpt-5.4-mini")
        gastos_de_api.registrar("claude", "claude-haiku-5-5", {})
        return {"ok": True}

    monkeypatch.setattr(aquecimento, "iniciar", aquecer)
    assert c.post(f"/api/profiles/{perfil}/aquecer").is_success
    esperado = [{"provedor": "openai", "chamadas": 1, "sem_valor": 0, "valor_usd": 0.1065},
                {"provedor": "claude", "chamadas": 1, "sem_valor": 1, "valor_usd": 0.0}]
    assert c.get(rota).json() == esperado

    for pessoa in (usuario, membro):
        assert entrar(c, pessoa["email"]).is_success
        assert c.get("/api/faturamento").json()["admin"] is False
        assert c.get(rota, params={"conta": admin["id"]}).json() == []
        with gastos_de_api.da_conta(pessoa["id"]):
            gastos_de_api.registrar("claude", "claude-sonnet-5-5", {
                "usage": {"input_tokens": 1000, "output_tokens": 200},
            })
        assert c.get(rota).json() == [{"provedor": "claude", "chamadas": 1, "sem_valor": 0, "valor_usd": 0.004}]
    assert entrar(c, admin["email"]).is_success
    assert c.get(rota).json() == esperado


def test_registra_imagem_mesmo_quando_o_conteudo_nao_pode_ser_usado(tmp_db, monkeypatch):
    def enviar(_):
        return httpx.Response(200, json={
            "usage": {"input_tokens_details": {"text_tokens": 100, "image_tokens": 0}, "output_tokens": 2000},
            "data": [],
        })

    cliente = httpx.Client(transport=httpx.MockTransport(enviar))
    monkeypatch.setattr(branding_geracao.httpx, "Client", lambda **_: cliente)
    with gastos_de_api.da_conta("aberto"), pytest.raises(branding_geracao.HTTPException):
        branding_geracao.gerar_png("Imagem de teste", configuracao=("teste", "gpt-image-2.6-flare", "openai"))
    assert gastos_de_api.resumo("aberto") == [
        {"provedor": "openai", "chamadas": 1, "sem_valor": 0, "valor_usd": 0.0605},
    ]
