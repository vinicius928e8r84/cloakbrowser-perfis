from __future__ import annotations

from starlette.testclient import TestClient

from backend.tests.apoio_crm import (
    CHAVE_FICTICIA,
    criar_perfil,
    criar_pessoa,
    criar_primeiro_admin,
    criar_tarefa,
    entrar,
    sair,
)


def test_criar_tarefa_minima(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Revisar perfis da loja")
    assert tarefa["estado"] == "a_fazer"
    assert tarefa["prioridade"] == "media"
    assert tarefa["links"] == []


def test_tarefa_sem_titulo_e_recusada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    assert app_client.post("/api/tarefas", json={"titulo": "  "}).status_code == 422


def test_estado_invalido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    assert app_client.post(
        "/api/tarefas", json={"titulo": "Tarefa", "estado": "voando"}
    ).status_code == 422


def test_prazo_invalido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    assert app_client.post(
        "/api/tarefas", json={"titulo": "Tarefa", "prazo": "31/12/2026"}
    ).status_code == 422


def test_listar_filtra_por_estado_e_responsavel(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    criar_tarefa(app_client, "Abrir perfil")
    criar_tarefa(app_client, "Conferir anexo", estado="fazendo", responsavel_id=pessoa["id"])
    assert len(app_client.get("/api/tarefas").json()["itens"]) == 2
    assert len(app_client.get("/api/tarefas?estado=fazendo").json()["itens"]) == 1
    assert len(
        app_client.get(f"/api/tarefas?responsavel_id={pessoa['id']}").json()["itens"]
    ) == 1


def test_concluir_preenche_data_e_grava_evento(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Fechar o mês")
    resposta = app_client.put(f"/api/tarefas/{tarefa['id']}", json={"estado": "feito"})
    assert resposta.status_code == 200
    assert resposta.json()["concluido_em"]
    tipos = [evento["tipo"] for evento in resposta.json()["eventos"]]
    assert "mudanca" in tipos


def test_reabrir_limpa_a_data_de_conclusao(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Fechar o mês", estado="feito")
    resposta = app_client.put(f"/api/tarefas/{tarefa['id']}", json={"estado": "fazendo"})
    assert resposta.json()["concluido_em"] is None


def test_reordenar_guarda_a_ordem(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Arrastar no Kanban")
    resposta = app_client.post(f"/api/tarefas/{tarefa['id']}/ordem", json={"sort_order": 5})
    assert resposta.status_code == 200
    assert resposta.json()["sort_order"] == 5


def test_comentario_aparece_nos_eventos(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Conversar com a equipe")
    resposta = app_client.post(
        f"/api/tarefas/{tarefa['id']}/eventos", json={"texto": "Comecei a revisar."}
    )
    assert resposta.status_code == 201
    eventos = app_client.get(f"/api/tarefas/{tarefa['id']}/eventos").json()["itens"]
    assert any(evento["texto"] == "Comecei a revisar." for evento in eventos)


def test_credencial_em_comentario_e_recusada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Sem segredo na tarefa")
    resposta = app_client.post(
        f"/api/tarefas/{tarefa['id']}/eventos",
        json={"texto": "usa o proxy usuario:senha123@192.0.2.10:8080"},
    )
    assert resposta.status_code == 422
    assert "credencial" in resposta.json()["detail"].lower()


def test_chave_de_ia_em_titulo_e_recusada(app_client: TestClient):
    criar_primeiro_admin(app_client)
    resposta = app_client.post(
        "/api/tarefas", json={"titulo": f"colar {CHAVE_FICTICIA} no painel"}
    )
    assert resposta.status_code == 422
    assert "credencial" in resposta.json()["detail"].lower()


def test_texto_normal_com_arroba_passa(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Falar com a loja as 10:30 no chat")
    assert tarefa["titulo"] == "Falar com a loja as 10:30 no chat"


def test_ligar_tarefa_a_perfil_guarda_o_rotulo(app_client: TestClient):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil da loja")
    tarefa = criar_tarefa(app_client, "Conferir login", links=[{"kind": "perfil", "ref_id": perfil}])
    assert tarefa["links"][0]["rotulo"] == "Perfil da loja"
    assert "proxy" not in tarefa["links"][0]


def test_ligar_duas_vezes_no_mesmo_perfil_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil da loja")
    tarefa = criar_tarefa(app_client, "Conferir login")
    assert app_client.post(
        f"/api/tarefas/{tarefa['id']}/links", json={"kind": "perfil", "ref_id": perfil}
    ).status_code == 201
    assert app_client.post(
        f"/api/tarefas/{tarefa['id']}/links", json={"kind": "perfil", "ref_id": perfil}
    ).status_code == 409


def test_kind_desconhecido_e_recusado(app_client: TestClient):
    criar_primeiro_admin(app_client)
    tarefa = criar_tarefa(app_client, "Ligação estranha")
    resposta = app_client.post(
        f"/api/tarefas/{tarefa['id']}/links", json={"kind": "planilha", "ref_id": "x"}
    )
    assert resposta.status_code == 422


def test_filtrar_tarefas_por_perfil(app_client: TestClient):
    criar_primeiro_admin(app_client)
    perfil = criar_perfil(app_client, "Perfil filtrado")
    criar_tarefa(app_client, "Com vínculo", links=[{"kind": "perfil", "ref_id": perfil}])
    criar_tarefa(app_client, "Sem vínculo")
    itens = app_client.get(f"/api/tarefas?perfil_id={perfil}").json()["itens"]
    assert [item["titulo"] for item in itens] == ["Com vínculo"]


def test_admin_apaga_operador_cancela(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    tarefa = criar_tarefa(app_client, "Apagar depois", responsavel_id=pessoa["id"])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    resposta = app_client.delete(f"/api/tarefas/{tarefa['id']}")
    assert resposta.status_code == 200
    assert resposta.json()["resultado"] == "cancelada"
    sair(app_client)
    tarefa_dois = criar_tarefa(app_client, "Outra tarefa")
    assert app_client.delete(f"/api/tarefas/{tarefa_dois['id']}").json()["resultado"] == "apagada"
    assert pessoa["papel"] == "operador"


def test_tarefa_de_outro_responsavel_nao_aparece(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pessoa = criar_pessoa(app_client, "Operador Um", "operador@exemplo.com")
    tarefa = criar_tarefa(app_client, "Tarefa de outro", responsavel_id=pessoa["id"])
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.delete(f"/api/tarefas/{tarefa['id']}").status_code == 200
    sair(app_client)
    entrar(app_client, "admin@exemplo.com")
    restante = app_client.post("/api/tarefas", json={"titulo": "Só do admin"}).json()
    sair(app_client)
    entrar(app_client, "operador@exemplo.com")
    assert app_client.delete(f"/api/tarefas/{restante['id']}").status_code == 404
