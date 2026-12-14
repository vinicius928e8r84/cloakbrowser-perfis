from __future__ import annotations

import datetime
import os

from starlette.testclient import TestClient

from backend.tests.apoio_crm import (
    criar_perfil,
    criar_pessoa,
    criar_primeiro_admin,
    criar_tarefa,
    entrar,
    sair,
)


def test_tarefa_atribuida_gera_aviso_para_o_responsavel(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    criar_tarefa(app_client, "Conferir anexos", responsavel_id=pessoa["id"])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    itens = app_client.get("/api/notificacoes").json()["itens"]
    tipos = [item["tipo"] for item in itens]
    assert "atribuida" in tipos


def test_comentario_de_outra_pessoa_aparece_e_o_proprio_nao(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    tarefa = criar_tarefa(app_client, "Falar da tarefa", responsavel_id=pessoa["id"])
    app_client.post(f"/api/tarefas/{tarefa['id']}/eventos", json={"texto": "Olha isso."})
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    comentarios = [
        item for item in app_client.get("/api/notificacoes").json()["itens"]
        if item["tipo"] == "comentario"
    ]
    assert len(comentarios) == 1
    app_client.post(f"/api/tarefas/{tarefa['id']}/eventos", json={"texto": "Resposta minha."})
    comentarios = [
        item for item in app_client.get("/api/notificacoes").json()["itens"]
        if item["tipo"] == "comentario"
    ]
    assert len(comentarios) == 1


def test_marcar_lidas_avanca_o_cursor(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    criar_tarefa(app_client, "Primeira", responsavel_id=pessoa["id"])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.get("/api/notificacoes").json()["itens"]
    assert app_client.post("/api/notificacoes/lidas", json={}).status_code == 200
    assert app_client.get("/api/notificacoes").json()["itens"] == []


def test_acesso_local_nao_tem_caixa_de_avisos(app_client: TestClient):
    assert app_client.get("/api/notificacoes").status_code == 200
    assert app_client.post("/api/notificacoes/lidas", json={}).status_code == 422


def test_tarefa_atrasada_aparece_como_prazo(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    criar_tarefa(app_client, "Entregar antes", responsavel_id=pessoa["id"], prazo="2021-01-01")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    itens = app_client.get("/api/notificacoes").json()["itens"]
    assert any(item["tipo"] == "prazo" for item in itens)


def test_tarefa_invisivel_nao_gera_aviso(app_client: TestClient):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil fechado")
    tarefa = criar_tarefa(app_client, "Tarefa secreta", links=[{"kind": "perfil", "ref_id": perfil}])
    app_client.post(f"/api/tarefas/{tarefa['id']}/eventos", json={"texto": "Detalhe interno."})
    criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.get("/api/notificacoes").json()["itens"] == []


def test_automacao_marca_tarefa_atrasada_uma_vez_por_dia(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Atrasada", prazo="2021-01-01")
    primeira = app_client.post("/api/automacoes/rodar").json()
    assert primeira["rodou"] is True
    assert primeira["atrasadas"] == 1
    segunda = app_client.post("/api/automacoes/rodar").json()
    assert segunda["atrasadas"] == 0
    eventos = app_client.get(f"/api/tarefas/{tarefa['id']}/eventos").json()["itens"]
    assert [evento["tipo"] for evento in eventos].count("automatico") == 1


def test_automacao_cobra_meta_fora_do_ritmo(app_client: TestClient):
    criar_primeiro_admin(app_client)
    hoje = datetime.date.today()
    inicio = (hoje - datetime.timedelta(days=30)).isoformat()
    fim = (hoje + datetime.timedelta(days=1)).isoformat()
    app_client.post(
        "/api/metas",
        json={
            "titulo": "Meta atrasada",
            "alvo": 100,
            "inicio": inicio,
            "fim": fim,
            "responsavel_id": app_client.get("/api/pessoas").json()["itens"][0]["id"],
        },
    )
    resultado = app_client.post("/api/automacoes/rodar").json()
    assert resultado["metas"] == 1
    titulos = [item["titulo"] for item in app_client.get("/api/tarefas").json()["itens"]]
    assert any("Meta atrasada" in titulo for titulo in titulos)


def test_automacao_cobra_perfil_parado(app_client: TestClient, tmp_db):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil esquecido")
    pessoa = app_client.get("/api/pessoas").json()["itens"][0]
    app_client.patch(f"/api/profiles/{perfil}/dono", json={"owner_person_id": pessoa["id"]})
    pasta = tmp_db / "profiles" / perfil
    pasta.mkdir(parents=True)
    antigo = (datetime.datetime.now() - datetime.timedelta(days=30)).timestamp()
    os.utime(pasta, (antigo, antigo))
    resultado = app_client.post("/api/automacoes/rodar").json()
    assert resultado["perfis"] == 1
    itens = app_client.get("/api/tarefas").json()["itens"]
    assert any("Perfil parado" in item["titulo"] for item in itens)


def test_automacao_desligada_nao_cria_nada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    criar_tarefa(app_client, "Atrasada", prazo="2021-01-01")
    assert app_client.get("/api/notificacoes").status_code == 200
    assert app_client.get("/api/tarefas").json()["itens"][0]["comentarios"] == 0
