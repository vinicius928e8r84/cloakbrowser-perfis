from __future__ import annotations

from starlette.testclient import TestClient

from backend.tests.apoio_crm import (
    SENHA,
    amizade_aceita,
    criar_perfil,
    criar_pessoa,
    criar_primeiro_admin,
    criar_tarefa,
    entrar,
    sair,
)


def _montar(app_client: TestClient) -> dict:
    admin = criar_primeiro_admin(app_client)
    operador = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    leitor = criar_pessoa(app_client, "Leitor Um", "leitor@exemplo.com", papel="leitor")
    amizade_aceita(admin, operador)
    return {"admin": admin, "operador": operador, "leitor": leitor}


def test_operador_sem_acesso_nao_ve_tarefa_ligada_ao_perfil(app_client: TestClient):
    _montar(app_client)
    perfil = criar_perfil(app_client, "Perfil restrito")
    tarefa = criar_tarefa(app_client, "Conferir perfil", links=[{"kind": "perfil", "ref_id": perfil}])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.get("/api/tarefas").json()["itens"] == []
    assert app_client.get(f"/api/tarefas/{tarefa['id']}").status_code == 404


def test_liberar_acesso_ao_perfil_preserva_tarefa_privada(app_client: TestClient):
    pessoas = _montar(app_client)
    perfil = criar_perfil(app_client, "Perfil liberado")
    tarefa = criar_tarefa(app_client, "Conferir perfil", links=[{"kind": "perfil", "ref_id": perfil}])
    resposta = app_client.post(
        f"/api/profiles/{perfil}/acesso",
        json={"pessoa_id": pessoas["operador"]["id"], "nivel": "ver"},
    )
    assert resposta.status_code == 201
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.get(f"/api/tarefas/{tarefa['id']}").status_code == 404


def test_tarefa_da_equipe_aparece_para_o_membro(app_client: TestClient):
    pessoas = _montar(app_client)
    equipe = app_client.post("/api/equipes", json={"nome": "Equipe Alfa"}).json()
    app_client.post(
        f"/api/equipes/{equipe['id']}/membros", json={"pessoa_id": pessoas["operador"]["id"]}
    )
    tarefa = criar_tarefa(app_client, "Tarefa da equipe", equipe_id=equipe["id"], mostrar_equipe=True)
    criar_tarefa(app_client, "Privada da equipe", equipe_id=equipe["id"])
    caminho = f"/api/tarefas/{tarefa['id']}"
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    itens = app_client.get("/api/tarefas").json()["itens"]
    assert [item["titulo"] for item in itens] == ["Tarefa da equipe"]
    assert itens[0]["pode_editar"] is False
    assert app_client.get(caminho).json()["pode_editar"] is False
    assert app_client.put(caminho, json={"estado": "feito"}).status_code == 403
    assert app_client.post(caminho + "/eventos", json={"texto": "Teste"}).status_code == 403
    assert app_client.post(caminho + "/ordem", json={"sort_order": 1}).status_code == 403
    assert app_client.post(caminho + "/links", json={}).status_code == 403
    assert app_client.delete(caminho + "/links/teste").status_code == 403
    assert app_client.delete(caminho).status_code == 403
    sair(app_client)
    entrar(app_client, "leitor@exemplo.com")
    assert app_client.get(caminho).status_code == 404


def test_responsavel_ve_a_tarefa_sem_vinculo(app_client: TestClient):
    pessoas = _montar(app_client)
    criar_tarefa(app_client, "Minha tarefa", responsavel_id=pessoas["operador"]["id"])
    criar_tarefa(app_client, "Tarefa de outro")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    itens = app_client.get("/api/tarefas").json()["itens"]
    assert [item["titulo"] for item in itens] == ["Minha tarefa"]


def test_link_para_perfil_sem_acesso_da_403(app_client: TestClient):
    contas = _montar(app_client)
    plus = criar_pessoa(app_client, "Plus", "plus@exemplo.com", "plus")
    amizade_aceita(contas["admin"], plus)
    perfil = criar_perfil(app_client, "Perfil fechado")
    assert app_client.post("/api/grupos", json={"nome": "Equipe", "primeira": "Principal"}).is_success
    assert app_client.post("/api/grupos/membros", json={
        "pessoa_id": plus["id"], "grupo": "Equipe", "gerenciar": True,
    }).is_success
    sair(app_client)
    entrar(app_client, plus["email"])
    tarefa = criar_tarefa(app_client, "Tarefa do grupo", destino={"grupo": "Equipe", "subgrupo": None})
    resposta = app_client.post(
        f"/api/tarefas/{tarefa['id']}/links", json={"kind": "perfil", "ref_id": perfil}
    )
    assert resposta.status_code == 403


def test_leitor_pode_consultar_sem_comentar(app_client: TestClient):
    pessoas = _montar(app_client)
    tarefa = criar_tarefa(app_client, "Tarefa visível", responsavel_id=pessoas["leitor"]["id"])
    sair(app_client)
    entrar(app_client, "leitor@exemplo.com")
    assert app_client.post("/api/tarefas", json={"titulo": "Tentativa"}).status_code == 403
    assert app_client.get(f"/api/tarefas/{tarefa['id']}").status_code == 200
    resposta = app_client.post(
        f"/api/tarefas/{tarefa['id']}/eventos", json={"texto": "Só um comentário."}
    )
    assert resposta.status_code == 403


def test_dono_do_perfil_administra_o_acesso(app_client: TestClient):
    _montar(app_client)
    titular = criar_pessoa(app_client, "Essencial", "essencial@exemplo.com", "essencial")
    outro = app_client.post(
        "/api/pessoas",
        json={"nome": "Pessoa Tres", "email": "pessoa.tres@exemplo.com", "papel": "operador",
              "senha": SENHA},
    ).json()
    amizade_aceita(titular, outro)
    perfil = criar_perfil(app_client, "Perfil pessoal")
    assert app_client.patch(
        f"/api/profiles/{perfil}/dono", json={"owner_person_id": titular["id"]}
    ).status_code == 200
    assert app_client.get(f"/api/profiles/{perfil}").status_code == 403
    assert perfil not in app_client.get("/api/grupos").json()["dados"]["ownedPersonalProfiles"]
    sair(app_client)
    entrar(app_client, titular["email"])
    assert perfil in app_client.get("/api/grupos").json()["dados"]["ownedPersonalProfiles"]
    resposta = app_client.post(
        f"/api/profiles/{perfil}/acesso", json={"pessoa_id": outro["id"], "nivel": "usar"}
    )
    assert resposta.status_code == 201
    lista = app_client.get(f"/api/profiles/{perfil}/acesso").json()["itens"]
    assert lista[0]["pessoa_id"] == outro["id"]


def test_quem_nao_administra_o_perfil_nao_troca_o_dono(app_client: TestClient):
    pessoas = _montar(app_client)
    perfil = criar_perfil(app_client, "Perfil de ninguem")
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    resposta = app_client.patch(
        f"/api/profiles/{perfil}/dono", json={"owner_person_id": pessoas["operador"]["id"]}
    )
    assert resposta.status_code == 403


def test_admin_ve_todas_as_tarefas(app_client: TestClient):
    _montar(app_client)
    perfil = criar_perfil(app_client, "Perfil restrito")
    criar_tarefa(app_client, "Tarefa com vinculo", links=[{"kind": "perfil", "ref_id": perfil}])
    criar_tarefa(app_client, "Tarefa solta")
    assert len(app_client.get("/api/tarefas").json()["itens"]) == 2


def test_resposta_de_tarefa_nao_vaza_dados_do_perfil(app_client: TestClient):
    _montar(app_client)
    perfil = app_client.post(
        "/api/profiles", json={"name": "Perfil da loja", "proxy": "http://192.0.2.10:8080"}
    ).json()["id"]
    tarefa = criar_tarefa(app_client, "Conferir saida", links=[{"kind": "perfil", "ref_id": perfil}])
    texto = str(tarefa)
    assert "192.0.2.10" not in texto
    assert "user_data_dir" not in texto
    assert tarefa["links"][0]["ref_id"] == perfil
