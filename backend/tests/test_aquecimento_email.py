from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr

from backend import aquecimento_email
from backend.aquecimento_email import (
    EmailDoPerfil,
    LoginInterrompido,
    _proximo_passo,
    _Tentativas,
)
from backend.informacoes_usuario_routes import InformacoesUsuario

AGORA = [0.0]


class PaginaFalsa:
    def __init__(self):
        self.url = "about:blank"
        self.ida: list[str] = []

    async def goto(self, url, **_opcoes):
        self.ida.append(url)
        self.url = url

    async def bring_to_front(self):
        pass

    def is_closed(self):
        return False

    async def title(self):
        return ""


class ContextoFalso:
    def __init__(self, paginas=()):
        self.pages = list(paginas)
        self.criadas: list[PaginaFalsa] = []

    async def new_page(self):
        pagina = PaginaFalsa()
        self.criadas.append(pagina)
        self.pages.append(pagina)
        return pagina


def tela(**campos) -> dict:
    base = {
        "url": "https://login.live.com/", "titulo": "Sign in", "caixa": False, "titulo_mail": False,
        "identidade": False, "usuario": False, "senha": False, "captcha": False, "verificacao": False,
        "bloqueado": False, "senha_errada": False, "termos": False, "kmsi": False, "passkey": False,
        "recuperacao": False, "botoes": [], "conta": "desconhecida",
    }
    base.update(campos)
    return base


def perfil(senha: str | None = "segredo") -> EmailDoPerfil:
    return EmailDoPerfil("pessoa@example.org", (("Outlook", "pessoa@example.org"),),
                         SecretStr(senha) if senha else None)


def preparar(monkeypatch, estados: list[dict], acoes: list | None = None) -> list:
    acoes = acoes if acoes is not None else []
    indice = {"i": 0}

    async def ler(_pagina, _email):
        valor = estados[min(indice["i"], len(estados) - 1)]
        indice["i"] += 1
        return valor

    async def preencher(_pagina, seletores, valor):
        campo = "usuario" if seletores == aquecimento_email.CAMPOS_USUARIO else "senha"
        acoes.append(("preencher", campo, valor))
        return True

    async def enviar(_pagina):
        acoes.append(("enviar",))
        return True

    async def clicar(_pagina, rotulos):
        acoes.append(("clicar", tuple(rotulos)))
        return True

    async def pausa(_segundos):
        pass

    def relogio():
        AGORA[0] += 1.0
        return AGORA[0]

    monkeypatch.setattr(aquecimento_email, "_ler_tela", ler)
    monkeypatch.setattr(aquecimento_email, "_preencher_campo", preencher)
    monkeypatch.setattr(aquecimento_email, "_enviar", enviar)
    monkeypatch.setattr(aquecimento_email, "_clicar", clicar)
    monkeypatch.setattr(aquecimento_email, "_pausa", pausa)
    monkeypatch.setattr(aquecimento_email, "_relogio", relogio)
    return acoes


def entrar(perfil_logado: EmailDoPerfil, contexto: ContextoFalso | None = None) -> None:
    asyncio.run(aquecimento_email.entrar(contexto or ContextoFalso(), perfil_logado, asyncio.Event()))


def test_entrar_no_outlook_preenche_email_senha_e_confirma_a_caixa(monkeypatch):
    acoes = preparar(monkeypatch, [
        tela(usuario=True),
        tela(senha=True, conta="confere"),
        tela(url="https://outlook.live.com/mail/0/", caixa=True, titulo_mail=True),
    ])

    entrar(perfil())

    assert acoes == [
        ("preencher", "usuario", "pessoa@example.org"),
        ("enviar",),
        ("preencher", "senha", "segredo"),
        ("enviar",),
    ]


def test_intersticiais_sao_clicados_na_ordem(monkeypatch):
    acoes = preparar(monkeypatch, [
        tela(kmsi=True, botoes=["yes"]),
        tela(termos=True, botoes=["next"]),
        tela(passkey=True, botoes=["cancel"]),
        tela(recuperacao=True, botoes=["not now"]),
        tela(url="https://outlook.live.com/mail/0/", caixa=True, titulo_mail=True),
    ])

    entrar(perfil())

    assert [acao for acao in acoes if acao[0] == "clicar"] == [
        ("clicar", aquecimento_email.ROTULOS_DOS_INTERSTICIAIS["kmsi"]),
        ("clicar", aquecimento_email.ROTULOS_DOS_INTERSTICIAIS["termos"]),
        ("clicar", aquecimento_email.ROTULOS_DOS_INTERSTICIAIS["passkey"]),
        ("clicar", aquecimento_email.ROTULOS_DOS_INTERSTICIAIS["recuperacao"]),
    ]


@pytest.mark.parametrize(("campo", "mensagem"), [
    ("bloqueado", "tentativas de login"),
    ("senha_errada", "Senha do Outlook incorreta"),
    ("captcha", "captcha"),
    ("verificacao", "verificação da conta"),
])
def test_erros_do_login_interrompem_com_mensagem(monkeypatch, campo, mensagem):
    preparar(monkeypatch, [tela(**{campo: True})])

    with pytest.raises(LoginInterrompido, match=mensagem):
        entrar(perfil())


def test_nao_preenche_senha_de_outra_conta(monkeypatch):
    acoes = preparar(monkeypatch, [tela(senha=True, conta="outra")])

    with pytest.raises(LoginInterrompido, match="outra conta"):
        entrar(perfil())

    assert acoes == []


def test_sem_senha_do_outlook_nao_abre_pagina():
    contexto = ContextoFalso()

    with pytest.raises(LoginInterrompido, match="senha do Outlook"):
        entrar(perfil(senha=None), contexto)

    assert contexto.criadas == []


def test_caixa_ja_aberta_dispensa_login(monkeypatch):
    pagina = PaginaFalsa()
    pagina.url = "https://outlook.live.com/mail/0/"
    contexto = ContextoFalso([pagina])
    monkeypatch.setattr(aquecimento_email, "_caixa_do_outlook", AsyncMock(return_value=True))

    entrar(perfil(senha=None), contexto)

    assert contexto.criadas == []
    assert pagina.ida == []


def test_cadastro_guarda_senha_do_outlook_so_com_email_e_senha():
    com_senha = InformacoesUsuario(logins={"outlook": {"email": "pessoa@example.org", "password": "s3"}})
    perfil_logado = EmailDoPerfil.do_cadastro(com_senha)

    assert perfil_logado.contato == "pessoa@example.org"
    assert perfil_logado.senha_outlook is not None
    assert perfil_logado.senha_outlook.get_secret_value() == "s3"

    sem_senha = InformacoesUsuario(logins={"outlook": {"email": "pessoa@example.org", "password": ""}})
    assert EmailDoPerfil.do_cadastro(sem_senha).senha_outlook is None


@pytest.mark.parametrize(("campos", "esperado"), [
    ({"caixa": True, "titulo_mail": True}, "pronto"),
    ({"usuario": True}, "usuario"),
    ({"senha": True}, "senha"),
    ({"url": "https://privacynotice.account.microsoft.com/"}, "privacidade"),
    ({"url": "https://account.microsoft.com/"}, "ir_mail"),
    ({"url": "https://login.live.com/complete-client-signin-oauth-silent"}, "ir_mail"),
    ({"url": "about:blank"}, "ir_login"),
    ({}, "esperar"),
])
def test_proximo_passo_do_login(campos, esperado):
    assert _proximo_passo(tela(**campos), _Tentativas()) == esperado


def test_aviso_de_privacidade_depois_da_senha_vai_para_a_caixa():
    tela_privacidade = tela(url="https://privacynotice.account.microsoft.com/")

    assert _proximo_passo(tela_privacidade, _Tentativas(envios_senha=1)) == "ir_mail"
