from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi import HTTPException
from starlette.testclient import TestClient

from backend import catalogo, servidor_routes, subida
from backend import database as db
from backend.browser_instance import browser_mgr
from backend.tests.test_catalogo import perfis
from backend.tests.apoio_servidor import DoisMacs, dados_de_perfil_compartilhado

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


def esperar_a_subida(client: TestClient) -> dict:
    limite = time.monotonic() + 90
    while time.monotonic() < limite:
        estado = client.get("/api/subida").json()
        if not estado["ativo"]:
            return estado
        time.sleep(0.2)
    raise AssertionError("a subida não terminou")


def entrar(client: TestClient, macs: DoisMacs, nome: str, papel: str) -> None:
    macs.entrar(nome, client)
    macs.configurar_servidor(client)
    macs.ligar(client)
    assert client.post("/api/entrada/senha").json() == {"papel": papel}
    catalogo._travas.clear()


def entrar_e_concluir(client: TestClient, macs: DoisMacs, nome: str, papel: str) -> None:
    entrar(client, macs, nome, papel)
    assert client.post("/api/entrada/concluir").status_code == 200


def criar_antes(macs: DoisMacs, client: TestClient, nome: str, *nomes: str) -> list[dict]:
    macs.entrar(nome, client)
    criados = []
    for um in nomes:
        resposta = client.post("/api/profiles", json=dados_de_perfil_compartilhado(um))
        assert resposta.status_code == 201, resposta.text
        criados.append(resposta.json())
        pasta = Path(resposta.json()["user_data_dir"])
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "Local State").write_text(um)
    return criados


def nomes_do_servidor(client: TestClient) -> list[str]:
    client.post("/api/catalogo/conferir")
    return sorted(p["name"] for p in client.get("/api/profiles").json())


def test_perfis_que_o_mac_ja_tem_sobem_um_de_cada_vez_e_aparecem_no_outro_mac(app_client, macs):
    criar_antes(macs, app_client, "Mac A", "Loja 1", "Loja 2", "Loja 3")

    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    estado = esperar_a_subida(app_client)

    assert estado["total"] == 3
    assert estado["posicao"] == 3
    assert estado["aguardando"] == 0
    assert estado["erro"] is None
    assert not any(p["aguardando_envio"] for p in perfis(app_client).values())

    entrar_e_concluir(app_client, macs, "Mac B", "outro")
    esperar_a_subida(app_client)
    app_client.post("/api/catalogo/conferir")
    visto_em_b = perfis(app_client).values()
    assert sorted(p["name"] for p in visto_em_b) == ["Loja 1", "Loja 2", "Loja 3"]
    assert all(p["novo"] and p["trava"] is None for p in visto_em_b)


def test_perfil_ainda_nao_enviado_aguarda_e_nao_aparece_no_outro_mac(
    app_client, macs, monkeypatch: pytest.MonkeyPatch
):
    criar_antes(macs, app_client, "Mac A", "Loja 1")
    monkeypatch.setattr(subida.Subida, "iniciar", lambda self: False)

    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")

    assert [p["aguardando_envio"] for p in perfis(app_client).values()] == [True]
    assert app_client.get("/api/subida").json()["aguardando"] == 1
    assert app_client.get("/api/entrada/resumo").json()["perfis_subindo"] == 1

    entrar_e_concluir(app_client, macs, "Mac B", "outro")
    assert nomes_do_servidor(app_client) == []


def test_abrir_um_perfil_aguardando_envia_primeiro(app_client, macs, monkeypatch: pytest.MonkeyPatch):
    [perfil] = criar_antes(macs, app_client, "Mac A", "Loja 1")
    monkeypatch.setattr(subida.Subida, "iniciar", lambda self: False)
    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    assert perfis(app_client)[perfil["id"]]["aguardando_envio"] is True

    resposta = app_client.put(f"/api/profiles/{perfil['id']}", json={"notes": "mexi"})

    assert resposta.status_code == 200, resposta.text
    assert perfis(app_client)[perfil["id"]]["aguardando_envio"] is False
    entrar_e_concluir(app_client, macs, "Mac B", "outro")
    assert nomes_do_servidor(app_client) == ["Loja 1"]


def test_servidor_fora_deixa_aguardando_e_o_proximo_inicio_continua(
    app_client, macs, monkeypatch: pytest.MonkeyPatch
):
    criar_antes(macs, app_client, "Mac A", "Loja 1", "Loja 2")
    real = subida._no_servidor

    def fora(perfil_id: str) -> bool:
        raise HTTPException(502, subida.SEM_SERVIDOR)

    monkeypatch.setattr(subida, "_no_servidor", fora)
    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    estado = esperar_a_subida(app_client)
    assert estado["aguardando"] == 2
    assert estado["erro"] == subida.SEM_SERVIDOR
    assert all(p["aguardando_envio"] for p in perfis(app_client).values())

    monkeypatch.setattr(subida, "_no_servidor", real)
    assert app_client.post("/api/entrada/concluir").status_code == 200
    estado = esperar_a_subida(app_client)
    assert estado["aguardando"] == 0
    assert estado["erro"] is None


def test_fechar_no_meio_continua_do_que_faltava(app_client, macs, monkeypatch: pytest.MonkeyPatch):
    criar_antes(macs, app_client, "Mac A", "Loja 1", "Loja 2", "Loja 3")
    enviados: list[str] = []
    real = subida._no_servidor

    def cai_no_segundo(perfil_id: str) -> bool:
        if len(enviados) == 1:
            raise HTTPException(502, subida.SEM_SERVIDOR)
        enviados.append(perfil_id)
        return real(perfil_id)

    monkeypatch.setattr(subida, "_no_servidor", cai_no_segundo)
    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    assert esperar_a_subida(app_client)["aguardando"] == 2

    monkeypatch.setattr(subida, "_no_servidor", real)
    assert app_client.post("/api/entrada/concluir").status_code == 200
    estado = esperar_a_subida(app_client)
    assert estado["aguardando"] == 0
    assert estado["total"] == 2


def test_nome_ja_usado_sobe_e_os_dois_ficam_marcados(app_client, macs):
    criar_antes(macs, app_client, "Mac A", "Loja")
    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    esperar_a_subida(app_client)

    criar_antes(macs, app_client, "Mac B", "Loja")
    entrar_e_concluir(app_client, macs, "Mac B", "outro")
    esperar_a_subida(app_client)
    app_client.post("/api/catalogo/conferir")

    em_b = list(perfis(app_client).values())
    assert [p["name"] for p in em_b] == ["Loja", "Loja"]
    assert all(p["nome_repetido"] for p in em_b)
    assert not any(p["aguardando_envio"] for p in em_b)


def test_mesmo_codigo_ja_no_servidor_sobe_como_versao_separada(app_client, macs):
    [perfil] = criar_antes(macs, app_client, "Mac A", "Loja 1")
    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    esperar_a_subida(app_client)

    macs.entrar("Mac B", app_client)
    db.create_profile("Loja 1 do B", profile_id=perfil["id"])
    Path(db.user_data_dir_for(perfil["id"])).mkdir(parents=True, exist_ok=True)
    Path(db.user_data_dir_for(perfil["id"]), "Local State").write_text("do B")
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    assert app_client.post("/api/entrada/senha").json() == {"papel": "outro"}
    assert app_client.post("/api/entrada/concluir").status_code == 200
    esperar_a_subida(app_client)

    pasta = servidor_routes.criar_pasta_servidor()
    assert len(pasta.versoes_separadas(perfil["id"])) == 1
    assert len(pasta.versoes_normais(perfil["id"])) == 1
    assert perfis(app_client)[perfil["id"]]["aguardando_envio"] is False


def test_extensao_por_caminho_vira_copia_dentro_do_perfil_e_a_original_fica(
    app_client, macs, tmp_path: Path
):
    [perfil] = criar_antes(macs, app_client, "Mac A", "Loja 1")
    sem_chave = tmp_path / "origem" / "sem-chave"
    sem_chave.mkdir(parents=True)
    (sem_chave / "manifest.json").write_text(json.dumps({"manifest_version": 3, "name": "Tradutor", "version": "1"}))
    sumida = tmp_path / "origem" / "sumida"
    db.update_profile(perfil["id"], extension_paths=[str(sem_chave), str(sumida)])

    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    esperar_a_subida(app_client)

    guardadas = db.get_profile(perfil["id"])["extension_paths"]
    assert len(guardadas) == 2
    assert guardadas[0].startswith("extensions/")
    assert guardadas[1] == str(sumida)
    assert (Path(db.DATA_DIR) / "profile-home" / perfil["id"] / guardadas[0] / "manifest.json").is_file()
    assert "key" not in json.loads((sem_chave / "manifest.json").read_text())
    avisos = app_client.get("/api/emprestimo").json()["avisos"]
    assert any("Tradutor" in aviso and "recomeçam do zero" in aviso for aviso in avisos)
    assert any(str(sumida) in aviso and "não existem mais" in aviso for aviso in avisos)


def test_perfil_aberto_no_navegador_nao_sobe_nem_perde_a_trava(
    app_client, macs, monkeypatch: pytest.MonkeyPatch
):
    assert browser_mgr.emprestimo.subida.aberto == browser_mgr.is_active
    [aberto, fechado] = criar_antes(macs, app_client, "Mac A", "Aberto", "Fechado")
    monkeypatch.setattr(browser_mgr.emprestimo.subida, "aberto", lambda perfil_id: perfil_id == aberto["id"])

    entrar_e_concluir(app_client, macs, "Mac A", "primeiro")
    estado = esperar_a_subida(app_client)

    assert estado["aguardando"] == 1
    pasta = servidor_routes.criar_pasta_servidor()
    assert pasta.versoes_normais(aberto["id"]) == []
    assert len(pasta.versoes_normais(fechado["id"])) == 1
    assert perfis(app_client)[aberto["id"]]["aguardando_envio"] is True

    monkeypatch.setattr(browser_mgr.emprestimo.subida, "aberto", lambda perfil_id: False)
    assert app_client.post("/api/entrada/concluir").status_code == 200
    assert esperar_a_subida(app_client)["aguardando"] == 0
    assert len(servidor_routes.criar_pasta_servidor().versoes_normais(aberto["id"])) == 1
