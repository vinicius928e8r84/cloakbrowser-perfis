from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import catalogo, servidor_routes
from backend import database as db
from backend.servidor_transporte import TransporteLocal
from backend.tests.apoio_servidor import DoisMacs, dados_de_perfil_compartilhado

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


def entrar(client: TestClient, macs: DoisMacs, nome: str, papel: str) -> None:
    macs.entrar(nome, client)
    macs.configurar_servidor(client)
    macs.ligar(client)
    assert client.post("/api/entrada/senha").json() == {"papel": papel}
    catalogo._travas.clear()


@pytest.fixture()
def dois(app_client: TestClient, macs: DoisMacs):
    entrar(app_client, macs, "Mac A", "primeiro")
    return app_client, macs


def ir_para(client: TestClient, macs: DoisMacs, nome: str) -> None:
    macs.entrar(nome, client)
    catalogo._travas.clear()


def entrar_no_b(client: TestClient, macs: DoisMacs) -> None:
    entrar(client, macs, "Mac B", "outro")


def conferir(client: TestClient) -> dict:
    resposta = client.post("/api/catalogo/conferir")
    assert resposta.status_code == 200
    return resposta.json()


def perfis(client: TestClient) -> dict[str, dict]:
    return {p["id"]: p for p in client.get("/api/profiles").json()}


def criar(client: TestClient, nome: str) -> dict:
    resposta = client.post("/api/profiles", json=dados_de_perfil_compartilhado(nome))
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def tudo_no_disco(macs: DoisMacs) -> list[str]:
    return sorted(p.relative_to(macs.servidor).as_posix() for p in macs.servidor.rglob("*"))


def test_perfil_criado_em_a_aparece_em_b_com_o_selo_e_so_baixa_ao_abrir(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    assert not (macs.servidor / "perfis" / criado["id"] / "trava").exists()

    entrar_no_b(client, macs)
    assert conferir(client) == {"ligado": True, "servidor": True, "mensagem": None}
    visto = perfis(client)[criado["id"]]

    assert visto["name"] == "Loja"
    assert visto["novo"] is True
    assert visto["criado_em_mac"] == "Mac A"
    assert visto["trava"] is None
    assert not Path(visto["user_data_dir"]).exists()


def test_renomear_em_a_aparece_em_b_e_arquivar_em_a_some_de_b(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    entrar_no_b(client, macs)
    conferir(client)

    ir_para(client, macs, "Mac A")
    renomeado = client.put(f"/api/profiles/{criado['id']}", json={"name": "Loja nova", "notes": "oi"})
    assert renomeado.status_code == 200, renomeado.text
    ir_para(client, macs, "Mac B")
    conferir(client)
    assert perfis(client)[criado["id"]]["name"] == "Loja nova"
    assert perfis(client)[criado["id"]]["notes"] == "oi"

    ir_para(client, macs, "Mac A")
    assert client.post(f"/api/profiles/{criado['id']}/archive").status_code == 200
    ir_para(client, macs, "Mac B")
    conferir(client)
    assert perfis(client)[criado["id"]]["archived_at"]

    ir_para(client, macs, "Mac A")
    assert client.post(f"/api/profiles/{criado['id']}/unarchive").status_code == 200
    ir_para(client, macs, "Mac B")
    conferir(client)
    assert perfis(client)[criado["id"]]["archived_at"] is None


def test_arquivar_em_b_o_que_a_ja_arquivou_responde_sem_baixar_o_perfil(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    dados = Path(criado["user_data_dir"]) / "Default" / "Cookies"
    dados.parent.mkdir(parents=True)
    dados.write_bytes(b"sessao" * 1000)
    assert client.put(f"/api/profiles/{criado['id']}", json={"notes": "com dados"}).status_code == 200
    assert client.post(f"/api/profiles/{criado['id']}/archive").status_code == 200
    arquivado_em_a = perfis(client)[criado["id"]]["archived_at"]
    versoes = sorted((macs.servidor / "perfis" / criado["id"] / "restic" / "snapshots").iterdir())

    entrar_no_b(client, macs)
    conferir(client)
    resposta = client.post(f"/api/profiles/{criado['id']}/archive")

    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["archived_at"] == arquivado_em_a
    assert not Path(db.user_data_dir_for(criado["id"])).exists()
    assert not (macs.servidor / "perfis" / criado["id"] / "trava").exists()
    assert sorted((macs.servidor / "perfis" / criado["id"] / "restic" / "snapshots").iterdir()) == versoes


def test_editar_em_b_um_perfil_travado_por_a_e_recusado(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    entrar_no_b(client, macs)
    conferir(client)
    ir_para(client, macs, "Mac A")
    assert client.post(f"/api/servidor/perfis/{criado['id']}/trava").status_code == 200

    ir_para(client, macs, "Mac B")
    conferir(client)
    visto = perfis(client)[criado["id"]]
    assert visto["trava"]["mac"] == "Mac A"
    recusas = [
        client.put(f"/api/profiles/{criado['id']}", json={"name": "Outro"}),
        client.post(f"/api/profiles/{criado['id']}/archive"),
        client.post(f"/api/profiles/{criado['id']}/reset"),
        client.post(f"/api/profiles/{criado['id']}/duplicate"),
    ]
    assert [r.status_code for r in recusas] == [409, 409, 409, 409]
    assert "Mac A" in recusas[0].json()["detail"]
    assert perfis(client)[criado["id"]]["name"] == "Loja"
    assert perfis(client)[criado["id"]]["archived_at"] is None
    assert len(perfis(client)) == 1


def test_editar_pega_a_trava_envia_e_solta(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    antes = len(list((macs.servidor / "perfis" / criado["id"] / "restic" / "snapshots").iterdir()))

    assert client.put(f"/api/profiles/{criado['id']}", json={"notes": "x"}).status_code == 200

    pasta = macs.servidor / "perfis" / criado["id"]
    assert not (pasta / "trava").exists()
    assert len(list((pasta / "restic" / "snapshots").iterdir())) == antes + 1


def test_duplicar_e_resetar_pedem_o_perfil_livre_e_viram_versao_nova(dois):
    client, macs = dois
    criado = criar(client, "Loja")

    copia = client.post(f"/api/profiles/{criado['id']}/duplicate")
    assert copia.status_code == 201, copia.text
    assert (macs.servidor / "comum" / "catalogo" / f"{copia.json()['id']}.json").is_file()
    assert not (macs.servidor / "perfis" / copia.json()["id"] / "trava").exists()
    assert client.post(f"/api/profiles/{criado['id']}/reset").status_code == 200
    assert not (macs.servidor / "perfis" / criado["id"] / "trava").exists()


def test_dois_perfis_com_o_mesmo_nome_criados_ao_mesmo_tempo_sao_marcados(dois):
    client, macs = dois
    a = criar(client, "Loja")
    entrar_no_b(client, macs)
    b = db.create_profile("Loja")
    assert perfis(client)[b["id"]]["nome_repetido"] is False
    ir_para(client, macs, "Mac A")
    conferir(client)
    ir_para(client, macs, "Mac B")
    catalogo.publicar(servidor_routes.criar_pasta_servidor(), b["id"], "Mac B")
    conferir(client)

    visto = perfis(client)
    assert visto[a["id"]]["nome_repetido"] is True
    assert visto[b["id"]]["nome_repetido"] is True


def test_criar_sem_servidor_nao_cria(dois, monkeypatch: pytest.MonkeyPatch):
    client, macs = dois
    from backend.servidor_transporte import ErroDeTransporte

    def fora(*_a, **_k):
        raise ErroDeTransporte("sem rede")

    monkeypatch.setattr(TransporteLocal, "criar_pasta", fora)
    resposta = client.post("/api/profiles", json=dados_de_perfil_compartilhado("Loja"))

    assert resposta.status_code == 502
    assert "o perfil não foi criado" in resposta.json()["detail"]
    assert client.get("/api/profiles").json() == []


def test_desligado_nada_muda_e_nao_fala_com_o_servidor(app_client: TestClient, macs: DoisMacs, monkeypatch):
    macs.entrar("Mac A", app_client)
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: pytest.fail("falou com o servidor"))
    criado = criar(app_client, "Loja")
    app_client.put(f"/api/profiles/{criado['id']}", json={"name": "Outra"})
    app_client.post(f"/api/profiles/{criado['id']}/archive")

    assert conferir(app_client) == {"ligado": False, "servidor": False, "mensagem": None}
    visto = perfis(app_client)[criado["id"]]
    assert (visto["trava"], visto["novo"], visto["nome_repetido"]) == (None, False, False)


def test_nada_e_apagado(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    entrar_no_b(client, macs)
    conferir(client)
    ir_para(client, macs, "Mac A")
    client.put(f"/api/profiles/{criado['id']}", json={"name": "Nova"})
    client.post(f"/api/profiles/{criado['id']}/archive")
    ir_para(client, macs, "Mac B")
    conferir(client)
    antes_no_servidor = tudo_no_disco(macs)
    linhas_b = len(db.list_profiles())

    ir_para(client, macs, "Mac A")
    client.post(f"/api/profiles/{criado['id']}/unarchive")
    client.post(f"/api/profiles/{criado['id']}/duplicate")
    client.post(f"/api/profiles/{criado['id']}/reset")
    assert Path(db.user_data_dir_for(criado["id"])).is_dir()
    assert len(db.list_profiles()) == 2
    ir_para(client, macs, "Mac B")
    conferir(client)

    depois = set(tudo_no_disco(macs))
    assert not {c for c in antes_no_servidor if not c.endswith((".novo", "trava", "reserva"))} - depois
    assert len(db.list_profiles()) >= linhas_b
    assert criado["id"] in perfis(client)


def test_mudanca_de_b_so_de_um_campo_nao_desfaz_o_que_a_mudou_antes(dois):
    client, macs = dois
    criado = criar(client, "Loja")
    entrar_no_b(client, macs)
    conferir(client)
    lido_por_b = perfis(client)[criado["id"]]
    assert (lido_por_b["name"], lido_por_b["proxy"], lido_por_b["notes"]) == ("Loja", None, None)

    ir_para(client, macs, "Mac A")
    nova = client.put(f"/api/profiles/{criado['id']}", json={"name": "Loja nova", "proxy": "http://p:1"})
    assert nova.status_code == 200, nova.text
    ir_para(client, macs, "Mac B")
    conferir(client)
    assert perfis(client)[criado["id"]]["name"] == "Loja nova"
    assert client.put(f"/api/profiles/{criado['id']}", json={"notes": "nota de B"}).status_code == 200

    ir_para(client, macs, "Mac A")
    conferir(client)
    visto = perfis(client)[criado["id"]]
    assert (visto["name"], visto["proxy"], visto["notes"]) == ("Loja nova", "http://p:1", "nota de B")


def test_edicao_que_nao_enviou_fica_pendente_e_e_reenviada(dois, monkeypatch: pytest.MonkeyPatch):
    client, macs = dois
    criado = criar(client, "Loja")
    publicar = catalogo.publicar

    def fora(*_a, **_k):
        raise OSError("sem rede")

    monkeypatch.setattr(catalogo, "publicar", fora)
    resposta = client.put(f"/api/profiles/{criado['id']}", json={"notes": "x"})
    assert resposta.status_code == 502
    assert (macs.servidor / "perfis" / criado["id"] / "trava").exists()
    assert client.get("/api/emprestimo").json()["pendentes"] == [criado["id"]]

    monkeypatch.setattr(catalogo, "publicar", publicar)
    assert client.post(f"/api/profiles/{criado['id']}/enviar-agora").json() == {"enviado": True}
    assert not (macs.servidor / "perfis" / criado["id"] / "trava").exists()
    assert client.get("/api/emprestimo").json()["pendentes"] == []
