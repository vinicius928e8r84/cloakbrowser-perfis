from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import entrada, macs_do_compartilhamento, senha_do_mac, servidor_routes
from backend import database as db
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal, TransporteSftp

from .apoio_servidor import DoisMacs, escrever, ler_arvore

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)

ARQUIVOS = {"Default/Cookies": bytes(range(256)) * 8, "Local State": b"{}"}


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


def entrar_de_vez(macs: DoisMacs, client: TestClient, nome: str) -> None:
    macs.entrar(nome, client)
    macs.configurar_servidor(client)
    macs.ligar(client)
    assert client.post("/api/entrada/senha").status_code == 200
    assert client.post("/api/entrada/concluir").status_code == 200


def conferir(client: TestClient) -> dict:
    resposta = client.post("/api/compartilhamento/conferir")
    assert resposta.status_code == 200
    return resposta.json()


def mandar_um_perfil(client: TestClient) -> tuple[str, Path]:
    perfil = client.post("/api/profiles", json={"name": "Loja 1"}).json()
    raiz = Path(perfil["user_data_dir"])
    escrever(raiz, ARQUIVOS)
    assert client.post(f"/api/servidor/perfis/{perfil['id']}/versoes").status_code == 200
    return perfil["id"], raiz


def test_desligado_nao_fala_com_o_servidor_nem_com_o_keychain(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", app_client)
    falhar = pytest.fail
    monkeypatch.setattr(macs_do_compartilhamento, "listar", lambda pasta: falhar("falou com o servidor"))
    monkeypatch.setattr(entrada, "filevault", lambda: falhar("olhou o FileVault"))

    assert conferir(app_client) == {"ligado": False}


def test_a_lista_mostra_os_macs_que_entraram_com_nome_e_data(app_client: TestClient, macs: DoisMacs):
    entrar_de_vez(macs, app_client, "Mac A")
    entrar_de_vez(macs, app_client, "Mac B")
    macs.entrar("Mac C", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    macs.entrar("Mac B", app_client)

    visto_por_b = conferir(app_client)

    assert visto_por_b["servidor"] is True
    assert [m["nome"] for m in visto_por_b["macs"]] == ["Mac A", "Mac B"]
    assert [m["este"] for m in visto_por_b["macs"]] == [False, True]
    assert all(m["desde"] and not m["fora"] for m in visto_por_b["macs"])


def test_o_nome_novo_do_mac_aparece_sem_criar_outra_linha(app_client: TestClient, macs: DoisMacs):
    entrar_de_vez(macs, app_client, "Mac A")
    app_client.put("/api/entrada/nome", json={"nome": "Mac do escritório"})
    antes = conferir(app_client)["macs"]

    depois = conferir(app_client)["macs"]

    assert [m["nome"] for m in depois] == ["Mac do escritório"]
    assert depois[0]["desde"] == antes[0]["desde"]


def test_tirar_um_mac_marca_como_fora_diz_qual_aparelho_tirar_e_nao_apaga_nada(
    app_client: TestClient, macs: DoisMacs
):
    entrar_de_vez(macs, app_client, "Mac B")
    perfil_id, raiz = mandar_um_perfil(app_client)
    id_do_b = macs_do_compartilhamento.id_deste_mac()
    entrar_de_vez(macs, app_client, "Mac A")

    tirou = app_client.post(f"/api/compartilhamento/macs/{id_do_b}/tirar")

    assert tirou.status_code == 200
    assert tirou.json()["nome"] == "Mac B"
    instrucao = tirou.json()["instrucao"]
    assert '"mac-b"' in instrucao
    assert "painel da rede privada" in instrucao
    assert "não tira o aparelho" in instrucao
    na_lista = {m["nome"]: m for m in conferir(app_client)["macs"]}
    assert na_lista["Mac B"]["fora"] is True and na_lista["Mac B"]["fora_em"]
    assert na_lista["Mac A"]["fora"] is False
    assert (macs.servidor / "comum" / "macs" / f"{id_do_b}.json").is_file()
    macs.entrar("Mac B", app_client)
    assert db.get_profile(perfil_id) is not None
    assert ler_arvore(raiz) == ARQUIVOS


def test_um_mac_nao_se_tira_e_um_desconhecido_nao_existe(app_client: TestClient, macs: DoisMacs):
    entrar_de_vez(macs, app_client, "Mac A")
    meu = macs_do_compartilhamento.id_deste_mac()

    proprio = app_client.post(f"/api/compartilhamento/macs/{meu}/tirar")
    desconhecido = app_client.post("/api/compartilhamento/macs/nao-existe/tirar")

    assert proprio.status_code == 409
    assert "outro Mac" in proprio.json()["detail"]
    assert desconhecido.status_code == 404
    assert conferir(app_client)["macs"][0]["fora"] is False


def test_entrar_de_novo_pelo_assistente_volta_a_valer(app_client: TestClient, macs: DoisMacs):
    entrar_de_vez(macs, app_client, "Mac B")
    id_do_b = macs_do_compartilhamento.id_deste_mac()
    entrar_de_vez(macs, app_client, "Mac A")
    app_client.post(f"/api/compartilhamento/macs/{id_do_b}/tirar")
    macs.entrar("Mac B", app_client)

    assert app_client.post("/api/entrada/concluir").status_code == 200

    assert {m["nome"]: m["fora"] for m in conferir(app_client)["macs"]}["Mac B"] is False


def test_concluir_nao_falha_se_o_servidor_nao_deixa_registrar_o_mac(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    app_client.post("/api/entrada/senha")

    def fora(*_a, **_k):
        raise ErroDeTransporte("sem rede")

    monkeypatch.setattr(macs_do_compartilhamento, "registrar", fora)

    assert app_client.post("/api/entrada/concluir").json()["estado"] == "concluida"


@pytest.mark.parametrize("estado", ["desligado", "ligado"])
def test_a_linha_do_filevault_vem_do_mac(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch, estado: str
):
    entrar_de_vez(macs, app_client, "Mac A")
    monkeypatch.setattr(entrada, "filevault", lambda: estado)

    assert conferir(app_client)["filevault"] == estado


@pytest.mark.parametrize(
    ("uso", "avisa"), [(95, True), (81, True), (80, False), (12, False), (None, False)]
)
def test_aviso_quando_o_disco_do_servidor_passa_de_80(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch, uso, avisa: bool
):
    entrar_de_vez(macs, app_client, "Mac A")
    monkeypatch.setattr(TransporteLocal, "uso_do_disco", lambda self: uso)

    disco = conferir(app_client)["disco"]

    assert disco["percentual"] == uso
    if avisa:
        assert f"{uso}%" in disco["aviso"] and "disco do servidor" in disco["aviso"]
    else:
        assert disco["aviso"] is None


def test_servidor_fora_do_alcance_a_secao_ainda_responde_e_diz_o_motivo(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    entrar_de_vez(macs, app_client, "Mac A")

    def fora(self, *_a):
        raise ErroDeTransporte("sem rede")

    monkeypatch.setattr(TransporteLocal, "listar", fora)
    monkeypatch.setattr(TransporteLocal, "ler", fora)

    situacao = conferir(app_client)

    assert situacao["servidor"] is False
    assert "Não consegui falar com o servidor" in situacao["motivo"]
    assert situacao["macs"] == []
    assert situacao["filevault"] == "desligado"


def test_servidor_que_nao_existe_de_verdade_diz_que_nao_deu_para_falar_com_ele(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)

    def sftp_sem_servidor(comando, **_):
        erro = "ssh: Could not resolve hostname servidor-que-nao-existe.invalid"
        return subprocess.CompletedProcess(comando, 255, stdout="", stderr=erro)

    monkeypatch.setattr(
        servidor_routes,
        "TransporteSftp",
        lambda endereco, conta, known_hosts: TransporteSftp(endereco, conta, known_hosts, executar=sftp_sem_servidor),
    )

    situacao = conferir(app_client)

    assert situacao["servidor"] is False
    assert "Não consegui falar com o servidor" in situacao["motivo"]
    assert situacao["macs"] == []
    assert situacao["disco"] is None


def test_sumiu_o_arquivo_da_senha_o_manager_refaz_e_o_outro_mac_ainda_abre_os_perfis(
    app_client: TestClient, macs: DoisMacs
):
    entrar_de_vez(macs, app_client, "Mac A")
    senha = macs.chaveiros["Mac A"]
    perfil_id, raiz = mandar_um_perfil(app_client)
    (macs.servidor / "comum" / "senha-restic").unlink()

    situacao = conferir(app_client)

    assert (macs.servidor / "comum" / "senha-restic").read_text() == senha
    assert situacao["senha_refeita"]["mensagem"] == "A senha no servidor foi refeita a partir deste Mac."
    assert not list((macs.servidor / "comum").glob("senha-restic.estragada-*"))
    assert macs.chaveiros["Mac A"] == senha
    macs.entrar("Mac B", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    assert app_client.post("/api/entrada/senha").json() == {"papel": "outro"}
    baixado = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar").json()
    assert ler_arvore(Path(baixado["pasta"])) == ARQUIVOS
    macs.entrar("Mac A", app_client)
    assert db.get_profile(perfil_id) is not None
    assert ler_arvore(raiz) == ARQUIVOS


@pytest.mark.parametrize(
    "estragado",
    [b"", b"\xff\xfe\x00\x01", b"   \n", b"parte-da-sen"],
    ids=["vazio", "bytes-ilegiveis", "so-espaco", "cortado"],
)
def test_arquivo_estragado_fica_guardado_com_outro_nome_e_a_senha_e_refeita(
    app_client: TestClient, macs: DoisMacs, estragado: bytes
):
    entrar_de_vez(macs, app_client, "Mac A")
    senha = macs.chaveiros["Mac A"]
    mandar_um_perfil(app_client)
    (macs.servidor / "comum" / "senha-restic").write_bytes(estragado)

    situacao = conferir(app_client)

    assert (macs.servidor / "comum" / "senha-restic").read_text() == senha
    guardados = list((macs.servidor / "comum").glob("senha-restic.estragada-*"))
    assert len(guardados) == 1
    assert guardados[0].read_bytes() == estragado
    assert situacao["senha_refeita"]["quando"]
    assert conferir(app_client)["senha_refeita"] == situacao["senha_refeita"]
    assert len(list((macs.servidor / "comum").glob("senha-restic.estragada-*"))) == 1


def test_senha_do_keychain_que_nao_abre_as_versoes_nao_mexe_em_nada(
    app_client: TestClient, macs: DoisMacs
):
    entrar_de_vez(macs, app_client, "Mac A")
    senha = macs.chaveiros["Mac A"]
    mandar_um_perfil(app_client)
    macs.chaveiros["Mac A"] = "outra-senha-que-nao-abre"
    (macs.servidor / "comum" / "senha-restic").unlink()

    situacao = conferir(app_client)

    assert not (macs.servidor / "comum" / "senha-restic").exists()
    assert situacao["senha_refeita"] is None
    assert macs.chaveiros["Mac A"] == "outra-senha-que-nao-abre"
    assert senha != macs.chaveiros["Mac A"]


def test_servidor_sem_versoes_so_refaz_a_senha_que_sumiu_nunca_a_que_e_diferente(
    app_client: TestClient, macs: DoisMacs
):
    entrar_de_vez(macs, app_client, "Mac A")
    senha = macs.chaveiros["Mac A"]
    arquivo = macs.servidor / "comum" / "senha-restic"

    arquivo.write_text("senha-valida-de-outro-mac")
    assert conferir(app_client)["senha_refeita"] is None
    assert arquivo.read_text() == "senha-valida-de-outro-mac"

    arquivo.unlink()
    assert conferir(app_client)["senha_refeita"] is not None
    assert arquivo.read_text() == senha


def test_o_aviso_da_senha_refeita_fica_ate_ser_dispensado(app_client: TestClient, macs: DoisMacs):
    entrar_de_vez(macs, app_client, "Mac A")
    (macs.servidor / "comum" / "senha-restic").unlink()
    conferir(app_client)
    assert conferir(app_client)["senha_refeita"] is not None

    assert app_client.delete("/api/compartilhamento/aviso-da-senha").status_code == 200

    assert conferir(app_client)["senha_refeita"] is None


def test_a_folha_da_secao_so_sai_com_a_senha_do_mac(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    entrar_de_vez(macs, app_client, "Mac A")
    senha = macs.chaveiros["Mac A"]
    monkeypatch.setattr(senha_do_mac, "confere", lambda digitada: digitada == "senha-do-mac")

    errada = app_client.post("/api/compartilhamento/folha", json={"senha_do_mac": "palpite"})
    vazia = app_client.post("/api/compartilhamento/folha", json={"senha_do_mac": ""})
    certa = app_client.post("/api/compartilhamento/folha", json={"senha_do_mac": "senha-do-mac"})

    assert errada.status_code == 403 and vazia.status_code == 403
    assert errada.json() == {"detail": "A senha do Mac não confere."}
    assert certa.status_code == 200
    assert certa.json() == {"senha_do_restic": senha, "endereco": "servidor-de-teste", "conta": "arquivos"}


def test_fora_do_mac_nao_ha_como_conferir_a_senha_e_a_folha_nao_sai(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    entrar_de_vez(macs, app_client, "Mac A")
    monkeypatch.setattr(sys, "platform", "linux")

    recusa = app_client.post("/api/compartilhamento/folha", json={"senha_do_mac": "qualquer"})

    assert recusa.status_code == 409
    assert "só pode ser conferida num Mac" in recusa.json()["detail"]
    assert macs.chaveiros["Mac A"] not in recusa.text
