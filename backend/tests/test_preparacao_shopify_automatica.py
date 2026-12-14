from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException

from backend import (
    browser_instance,
    shopify_app,
    shopify_conta,
    shopify_dados,
    shopify_email,
    shopify_navegador,
    shopify_seguranca,
    totp_codigo,
)
from backend import (
    preparacao_shopify_automatica as modulo,
)
from backend.informacoes_usuario_routes import AppLojaOnline, InformacoesUsuario


def test_codigo_totp_segue_o_vetor_rfc():
    segredo = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp_codigo.codigo(segredo, instante=59, digitos=8) == "94287082"
    assert totp_codigo.codigo(segredo, instante=59) == "287082"


def test_confirmacao_do_email_extrai_link_e_codigo():
    texto = "Confirm your email. Your verification code is 123456."
    links = [
        {"href": "https://help.shopify.com/en", "texto": "Help"},
        {"href": "https://accounts.shopify.com/email-verifications/TOKEN123", "texto": "Confirm email"},
    ]
    confirmacao = shopify_email.confirmacao_do_email(texto, links)
    assert confirmacao.link == "https://accounts.shopify.com/email-verifications/TOKEN123"
    assert confirmacao.codigo == "123456"


def test_confirmacao_do_email_usa_link_do_texto():
    confirmacao = shopify_email.confirmacao_do_email(
        "Acesse https://accounts.shopify.com/email-verifications/TOKEN123 para confirmar.", [],
    )
    assert confirmacao.link == "https://accounts.shopify.com/email-verifications/TOKEN123"
    assert confirmacao.codigo is None


def test_dominio_da_loja_sai_da_url_do_admin():
    assert shopify_conta._dominio_da_url(
        "https://admin.shopify.com/signup/loja?shopPermanentDomain=loja-abc.myshopify.com"
    ) == "loja-abc.myshopify.com"
    assert shopify_conta._dominio_da_url("https://admin.shopify.com/store/loja-abc/home") == "loja-abc.myshopify.com"


def dados_base(**logins) -> InformacoesUsuario:
    return InformacoesUsuario.model_validate({
        "first_name": "Pessoa",
        "last_name": "Teste",
        "logins": {"outlook": {"email": "pessoa@example.org", "password": "senha-outlook"}, **logins},
    })


def test_dados_da_conta_usa_o_outlook_e_valida_o_perfil():
    dados = shopify_dados.dados_da_conta(dados_base(), "Loja teste")
    assert dados.email == "pessoa@example.org"
    assert dados.senha == "senha-outlook"
    assert dados.totp == ""
    assert dados.nome_loja == "Loja teste"

    with pytest.raises(shopify_navegador.ErroShopify, match="mesmo e-mail"):
        shopify_dados.dados_da_conta(dados_base(shopify={"email": "outro@example.org"}), "Loja")
    sem_nome = InformacoesUsuario.model_validate({"logins": {
        "outlook": {"email": "pessoa@example.org", "password": "senha"},
    }})
    with pytest.raises(shopify_navegador.ErroShopify, match="nome"):
        shopify_dados.dados_da_conta(sem_nome, "Loja")


def test_salvar_shopify_mescla_os_dados_e_preserva_o_resto(monkeypatch):
    base = dados_base(
        gmail={"email": "gmail@example.org", "password": "senha-gmail"},
        shopify={"apps": {"redirect": {"domain": "redireciona.myshopify.com"}}},
    )
    salvo = {}
    monkeypatch.setattr(modulo.chaveiro, "ler_segredo",
                        lambda _servico, _conta, _descricao: base.model_dump_json(exclude_none=True))
    def gravar(_servico, _conta, segredo, _descricao):
        salvo["json"] = segredo
    monkeypatch.setattr(modulo.chaveiro, "gravar_segredo", gravar)
    app = AppLojaOnline(domain="loja.myshopify.com", client_id="id", client_secret="segredo")
    modulo._salvar_shopify(
        "conta", base, email="pessoa@example.org", senha="senha-nova", two_factor="BASE32SECRET",
        recovery_codes="AAAA-BBBB-CCCC", app=app,
    )
    atual = InformacoesUsuario.model_validate_json(salvo["json"])
    assert atual.logins.shopify.email == "pessoa@example.org"
    assert atual.logins.shopify.password == "senha-nova"
    assert atual.logins.shopify.two_factor == "BASE32SECRET"
    assert atual.logins.shopify.recovery_codes == "AAAA-BBBB-CCCC"
    assert atual.logins.shopify.apps.online_store.client_secret == "segredo"
    assert atual.logins.shopify.apps.redirect.domain == "redireciona.myshopify.com"
    assert atual.logins.gmail.password == "senha-gmail"


def test_rodar_salva_conta_2fa_recuperacao_e_app(monkeypatch):
    perfil = "00000000-0000-0000-0000-000000000001"
    base = dados_base()
    dados = shopify_dados.dados_da_conta(base, "Loja teste")
    salvos = []
    recebidos = {}
    pagina = object()

    monkeypatch.setattr(modulo, "_ESTADOS", {})
    monkeypatch.setattr(modulo, "_TAREFAS", {})
    monkeypatch.setattr(modulo.database, "get_profile", lambda _perfil: {"id": perfil, "name": "Loja teste"})
    monkeypatch.setattr(browser_instance.browser_mgr, "running", {perfil: SimpleNamespace(context=object())})
    monkeypatch.setattr(modulo, "entrar_email", AsyncMock())
    monkeypatch.setattr(shopify_conta, "abrir_shopify",
                        AsyncMock(return_value=(pagina, "loja.myshopify.com")))

    async def ativar(_contexto, _pagina, _dados, _dominio, salvar_2fa):
        await salvar_2fa("SEGREDO2FA")
        return "SEGREDO2FA", ["AAAA-BBBB-CCCC", "DDDD-EEEE-FFFF"]

    monkeypatch.setattr(shopify_seguranca, "ativar_2fa", ativar)

    async def garantir(_contexto, _pagina, dados_app, dominio):
        recebidos["dados"] = dados_app
        recebidos["dominio"] = dominio
        return shopify_app.CredenciaisApp(dominio, "cliente-ficticio", "segredo-ficticio")

    monkeypatch.setattr(shopify_app, "garantir_app", garantir)
    monkeypatch.setattr(modulo, "_validar_app", lambda credencial, dominio: AppLojaOnline(
        domain=dominio, client_id=credencial.client_id, client_secret=credencial.client_secret,
    ))

    def salvar(_conta, _base, **campos):
        salvos.append(campos)

    monkeypatch.setattr(modulo, "_salvar_shopify", salvar)

    asyncio.run(modulo._rodar(perfil, base, dados, "conta-teste"))

    assert modulo._ESTADOS[perfil]["etapa"] == "ready"
    assert modulo._ESTADOS[perfil]["dominio"] == "loja.myshopify.com"
    assert recebidos["dados"].totp == "SEGREDO2FA"
    assert recebidos["dominio"] == "loja.myshopify.com"
    assert salvos[0] == {"email": "pessoa@example.org", "senha": "senha-outlook"}
    assert {"two_factor": "SEGREDO2FA"} in salvos
    assert {"recovery_codes": "AAAA-BBBB-CCCC DDDD-EEEE-FFFF"} in salvos
    assert any(campos.get("app") for campos in salvos)
    assert perfil not in modulo._TAREFAS


def test_iniciar_e_consultar_a_preparacao(monkeypatch):
    perfil = "00000000-0000-0000-0000-000000000001"
    monkeypatch.setattr(modulo, "_ESTADOS", {})
    monkeypatch.setattr(modulo, "_TAREFAS", {})
    monkeypatch.setattr(modulo, "carregar", lambda _perfil, _request: dados_base())
    monkeypatch.setattr(modulo, "conta_local", lambda _perfil, _request: "conta-teste")
    monkeypatch.setattr(modulo.database, "get_profile", lambda _perfil: {"id": perfil, "name": "Loja teste"})
    monkeypatch.setattr(modulo.catalogo, "extras_de", lambda _perfis: {perfil: {}})

    async def rodar(_perfil, _base, _dados, _conta):
        modulo._ESTADOS[_perfil] = {
            "etapa": "ready", "mensagem": "Pronto", "erro": None, "manual": False,
            "dominio": "loja.myshopify.com",
        }

    monkeypatch.setattr(modulo, "_rodar", rodar)
    async def cenario():
        await modulo.iniciar(UUID(perfil), None)
        tarefa = modulo._TAREFAS.get(perfil)
        if tarefa is not None:
            await tarefa
        return await modulo.consultar(UUID(perfil), None)

    estado = asyncio.run(cenario())
    assert estado["etapa"] == "ready"
    assert estado["dominio"] == "loja.myshopify.com"


def test_iniciar_sem_outlook_recusa(monkeypatch):
    perfil = "00000000-0000-0000-0000-000000000001"
    sem_outlook = InformacoesUsuario.model_validate({"first_name": "Pessoa", "last_name": "Teste"})
    monkeypatch.setattr(modulo, "_ESTADOS", {})
    monkeypatch.setattr(modulo, "_TAREFAS", {})
    monkeypatch.setattr(modulo, "carregar", lambda _perfil, _request: sem_outlook)
    monkeypatch.setattr(modulo, "conta_local", lambda _perfil, _request: "conta-teste")
    monkeypatch.setattr(modulo.database, "get_profile", lambda _perfil: {"id": perfil, "name": "Loja teste"})
    monkeypatch.setattr(modulo.catalogo, "extras_de", lambda _perfis: {perfil: {}})
    with pytest.raises(HTTPException) as erro:
        asyncio.run(modulo.iniciar(UUID(perfil), None))
    assert erro.value.status_code == 422
