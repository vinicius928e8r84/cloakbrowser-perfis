from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import extensions
from backend.tests.apoio_servidor import DoisMacs
from backend.tests.test_catalogo import conferir, criar, entrar, entrar_no_b, ir_para
from backend.tests.test_extensions import FIXED_KEY, make_extension

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


@pytest.fixture()
def dois(app_client: TestClient, macs: DoisMacs):
    entrar(app_client, macs, "Mac A", "primeiro")
    return app_client, macs


def adicionar(client: TestClient, pasta: Path, perfis: list[str]) -> list[dict]:
    resposta = client.post("/api/extensions/add", json={"folder": str(pasta), "profile_ids": perfis})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def extensoes_de(perfil_id: str) -> list[str]:
    return db.get_profile(perfil_id)["extension_paths"]


def abrir_no_b(client: TestClient, macs: DoisMacs, perfil_id: str) -> None:
    entrar_no_b(client, macs)
    conferir(client)
    assert client.put(f"/api/profiles/{perfil_id}", json={"notes": "b"}).status_code == 200


def test_a_mesma_extensao_sem_key_adicionada_no_b_nao_duplica_no_perfil_que_ja_tem(dois, tmp_path: Path):
    client, macs = dois
    perfil = criar(client, "Loja")["id"]
    adicionar(client, make_extension(tmp_path / "copia-de-a", "Bloqueador"), [perfil])
    entrada = extensoes_de(perfil)

    abrir_no_b(client, macs, perfil)
    resultado = adicionar(client, make_extension(tmp_path / "copia-de-b", "Bloqueador"), [perfil])

    assert [r["result"] for r in resultado] == ["falhou"]
    assert resultado[0]["mensagem"] == "Bloqueador já está neste perfil. Use Atualizar para trocar a pasta."
    assert extensoes_de(perfil) == entrada
    pastas = list((extensions.profile_home(perfil) / "extensions").iterdir())
    assert [p.name for p in pastas if not p.name.startswith(".")] == [entrada[0].removeprefix(extensions.ENTRY_PREFIX)]

    ir_para(client, macs, "Mac A")
    assert client.put(f"/api/profiles/{perfil}", json={"notes": "a"}).status_code == 200
    assert extensoes_de(perfil) == entrada


def test_no_b_a_extensao_sem_key_reaproveita_a_key_de_a_e_aparece_como_tambem_em(dois, tmp_path: Path):
    client, macs = dois
    primeiro = criar(client, "Loja 1")["id"]
    segundo = criar(client, "Loja 2")["id"]
    adicionar(client, make_extension(tmp_path / "copia-de-a", "Bloqueador"), [primeiro])
    entrada = extensoes_de(primeiro)

    abrir_no_b(client, macs, primeiro)
    resultado = adicionar(client, make_extension(tmp_path / "copia-de-b", "Bloqueador"), [segundo])

    assert [r["result"] for r in resultado] == ["adicionada"]
    assert extensoes_de(segundo) == entrada
    lista = client.get(f"/api/profiles/{segundo}/extensions").json()
    assert [(item["entry"], item["also_in"]) for item in lista] == [(entrada[0], ["Loja 1"])]


def test_perfil_com_extensao_de_mesmo_nome_e_outra_key_recusa_a_pasta_sem_key(
    app_client: TestClient, tmp_path: Path
):
    perfil = criar(app_client, "Loja")["id"]
    adicionar(app_client, make_extension(tmp_path / "com-key", "Bloqueador", key=FIXED_KEY), [perfil])

    resultado = adicionar(app_client, make_extension(tmp_path / "sem-key", "Bloqueador"), [perfil])

    assert resultado[0]["mensagem"] == "Bloqueador já está neste perfil. Use Atualizar para trocar a pasta."
    assert len(extensoes_de(perfil)) == 1


def test_no_mesmo_mac_outra_pasta_sem_key_de_mesmo_nome_usa_a_key_que_ja_esta_no_catalogo(
    app_client: TestClient, tmp_path: Path
):
    primeiro = criar(app_client, "Loja 1")["id"]
    segundo = criar(app_client, "Loja 2")["id"]
    adicionar(app_client, make_extension(tmp_path / "pasta-1", "Bloqueador"), [primeiro])

    adicionar(app_client, make_extension(tmp_path / "pasta-2", "Bloqueador"), [segundo])

    assert extensoes_de(segundo) == extensoes_de(primeiro)


def test_perfil_com_bloqueador_por_caminho_antigo_aceita_a_pasta_sem_key_de_mesmo_nome(
    app_client: TestClient, tmp_path: Path
):
    antiga = str(make_extension(tmp_path / "antiga", "Bloqueador"))
    perfil = criar(app_client, "Loja")["id"]
    assert app_client.put(f"/api/profiles/{perfil}", json={"extension_paths": [antiga]}).status_code == 200

    resultado = adicionar(app_client, make_extension(tmp_path / "nova", "Bloqueador"), [perfil])

    assert [r["result"] for r in resultado] == ["adicionada"]
    entradas = extensoes_de(perfil)
    assert entradas[0] == antiga
    assert len(entradas) == 2 and entradas[1].startswith(extensions.ENTRY_PREFIX)
