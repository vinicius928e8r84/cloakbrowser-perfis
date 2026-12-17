from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from backend import processos_perfil as processos


def test_eventos_preservam_outras_etapas_e_guardam_origem(tmp_path, monkeypatch):
    monkeypatch.setattr(processos.database, "DATA_DIR", tmp_path)
    perfil = str(uuid4())
    with ThreadPoolExecutor() as executor:
        list(executor.map(lambda etapa: processos.atualizar(perfil, etapa, origem="agente"), ["marca", "imagens", "tema"]))
    processos.atualizar(perfil, "marca", "pendente", "manual", "teste")
    atual = processos.ler(perfil)[processos.PROCESSO]
    assert atual["marca"]["estado"] == "pendente"
    assert atual["marca"]["origem"] == "manual"
    assert atual["marca"]["autor"] == "teste"
    assert atual["marca"]["atualizado_em"]
    assert atual["imagens"]["estado"] == atual["tema"]["estado"] == "concluido"
    assert atual["tema"]["origem"] == "agente"


def test_automacao_so_conclui_apos_sucesso(tmp_path, monkeypatch):
    monkeypatch.setattr(processos.database, "DATA_DIR", tmp_path)
    perfil = str(uuid4())
    with processos.acompanhar(perfil, "marca"):
        assert processos.ler(perfil)[processos.PROCESSO]["marca"]["estado"] == "em_andamento"
    assert processos.ler(perfil)[processos.PROCESSO]["marca"]["estado"] == "concluido"
    with pytest.raises(RuntimeError), processos.acompanhar(perfil, "imagens"):
        raise RuntimeError("Falha externa")
    assert processos.ler(perfil)[processos.PROCESSO]["imagens"]["estado"] == "erro"
    assert "tema" not in processos.ler(perfil)[processos.PROCESSO]


def test_api_processos_mescla_e_valida_etapas(app_client):
    perfil = app_client.post("/api/profiles", json={"name": "Processos"}).json()["id"]
    rota = f"/api/profiles/{perfil}/processos"
    assert app_client.get(rota).json() == {}
    assert app_client.patch(rota, json={"etapa": "marca", "estado": "concluido", "origem": "agente"}).status_code == 200
    assert app_client.patch(rota, json={"etapa": "tema", "estado": "em_andamento"}).status_code == 200
    assert app_client.patch(rota, json={"etapa": "inexistente", "estado": "concluido"}).status_code == 422
    assert app_client.patch(rota, json={"etapa": "tema", "estado": "inventado"}).status_code == 422
    atual = app_client.get(rota).json()[processos.PROCESSO]
    assert atual["marca"]["origem"] == "agente"
    assert atual["tema"]["estado"] == "em_andamento"
    assert app_client.get(f"/api/profiles/{uuid4()}/processos").status_code == 404


def test_cloud_exige_token_e_restringe_perfil(app_client):
    from backend.tests.apoio_crm import criar_pessoa, criar_primeiro_admin, entrar
    from backend.tests.test_cloud_perfis import token

    c = app_client
    dono = criar_primeiro_admin(c)
    outro = criar_pessoa(c, "Outra conta", "processos@example.test", "admin")
    cabecalho = token(c)
    perfil = processos.database.create_profile("Meu processo", titular_pessoal=dono["id"])["id"]
    rota = f"/cloud-api/v1/perfis/{perfil}/processos"
    assert c.get(rota).status_code == 401
    assert c.patch(rota, headers=cabecalho, json={"etapa": "marca", "estado": "concluido", "origem": "agente"}).status_code == 200
    assert c.get(rota, headers=cabecalho).json()[processos.PROCESSO]["marca"]["estado"] == "concluido"
    assert entrar(c, outro["email"]).is_success
    outro_token = token(c)
    assert c.get(rota, headers=outro_token).status_code == 404
    assert c.patch(rota, headers=outro_token, json={"etapa": "tema", "estado": "concluido"}).status_code == 404
