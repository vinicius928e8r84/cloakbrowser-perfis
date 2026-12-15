from __future__ import annotations

import os

from fastapi import Request

from . import acesso_perfis, conta_local, database, sessoes


def app_nativo() -> bool:
    return os.environ.get("CLOAKBROWSER_MANAGER_RUNTIME") == "native"


def exige_login() -> bool:
    if conta_local.exige_login():
        return True
    if not app_nativo() and not (database.DATA_DIR / "exigir-login-web").is_file():
        return False
    with database.get_db() as conn:
        return conn.execute("SELECT 1 FROM people WHERE papel IN ('fundador', 'admin') LIMIT 1").fetchone() is not None

def cookie_sessao() -> str:
    from . import main

    return "crm_session" if main.AUTH_TOKEN else "auth_token"


def pessoa_aberta() -> dict:
    return {
        "id": acesso_perfis.ID_ABERTO,
        "nome": "Acesso local",
        "email": "",
        "papel": "admin",
        "ativo": True,
        "deve_trocar_senha": False,
        "virtual": True,
    }


def pessoa_da_maquina() -> dict:
    return {
        "id": acesso_perfis.ID_DA_MAQUINA,
        "nome": "Token da máquina",
        "email": "",
        "papel": "admin",
        "ativo": True,
        "deve_trocar_senha": False,
        "virtual": True,
    }


def token_do_pedido(request: Request) -> str | None:
    token = request.cookies.get(cookie_sessao())
    if token:
        return token
    cabecalho = request.headers.get("authorization") or ""
    if cabecalho.lower().startswith("bearer "):
        return cabecalho[7:].strip() or None
    return None


def pessoa_atual(request: Request) -> dict:
    token = token_do_pedido(request)
    if token:
        with database.get_db() as conn:
            pessoa = sessoes.procurar(conn, token)
        if pessoa:
            pessoa["virtual"] = False
            return pessoa
    from . import main as servidor

    if servidor.AUTH_TOKEN is None:
        return pessoa_aberta()
    return pessoa_da_maquina()


def modo_atual(request: Request) -> str:
    pessoa = pessoa_atual(request)
    if pessoa.get("virtual"):
        return "aberto" if pessoa["id"] == acesso_perfis.ID_ABERTO else "token_maquina"
    return "sessao"


def estado_do_login(request: Request) -> dict[str, bool]:
    if not exige_login():
        return {}
    return {"conta_obrigatoria": pessoa_atual(request).get("virtual", False)}
