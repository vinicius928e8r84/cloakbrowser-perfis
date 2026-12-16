from __future__ import annotations

from uuid import uuid4

from starlette.testclient import TestClient

from backend import database

SENHA = "senha-forte-123"


def criar_primeiro_admin(
    client: TestClient, email: str = "admin@exemplo.com", nome: str = "Admin do time"
) -> dict:
    resposta = client.post(
        "/api/pessoas/primeiro-admin",
        json={"nome": nome, "email": email, "senha": SENHA},
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["pessoa"]


def entrar(client: TestClient, email: str, senha: str = SENHA) -> dict:
    resposta = client.post("/api/sessao", json={"email": email, "senha": senha})
    return resposta


def sair(client: TestClient) -> None:
    client.delete("/api/sessao")


def criar_pessoa(
    client: TestClient,
    nome: str,
    email: str,
    papel: str = "operador",
    senha: str = SENHA,
) -> dict:
    resposta = client.post(
        "/api/pessoas",
        json={"nome": nome, "email": email, "papel": papel, "senha": senha},
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def criar_perfil(client: TestClient, nome: str) -> str:
    resposta = client.post("/api/profiles", json={"name": nome})
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def criar_tarefa(client: TestClient, titulo: str, **campos) -> dict:
    resposta = client.post("/api/tarefas", json={"titulo": titulo, **campos})
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def com_token(token: str) -> dict:
    return {"cookie": f"auth_token={token}"}


def token_atual(client: TestClient) -> str:
    return client.cookies.get("auth_token") or ""


def amizade_aceita(origem: dict, *alvos: dict) -> None:
    with database.get_db() as conn, conn:
        conn.executemany(
            "INSERT INTO amizades (id, remetente, destinatario, apelido, aceita) VALUES (?, ?, ?, ?, 1)",
            [(str(uuid4()), origem["id"], alvo["id"], alvo["nome"]) for alvo in alvos],
        )
