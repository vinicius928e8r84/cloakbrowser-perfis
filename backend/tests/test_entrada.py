from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import chaveiro, entrada, mac_settings, servidor_routes, settings_store
from backend import database as db
from backend.servidor_transporte import TransporteLocal

from .apoio_servidor import escrever, ler_arvore

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


class DoisMacs:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        self.tmp_path = tmp_path
        self.mp = monkeypatch
        self.servidor = tmp_path / "pasta-do-servidor"
        self.servidor.mkdir()
        self.chaveiros: dict[str, str | None] = {}
        self.falhar_no_chaveiro = False
        self.nome = ""
        monkeypatch.setattr(servidor_routes, "TransporteSftp", lambda *a, **k: TransporteLocal(self.servidor))
        monkeypatch.setattr(chaveiro, "ler_senha", lambda: self.chaveiros.get(self.nome))
        monkeypatch.setattr(chaveiro, "gravar_senha", self._gravar)
        monkeypatch.setattr(entrada, "filevault", lambda: "desligado")

    def _gravar(self, senha: str) -> None:
        if self.falhar_no_chaveiro:
            raise chaveiro.SemChaveiro("O Keychain não deixou guardar a senha do restic.")
        self.chaveiros[self.nome] = senha

    def entrar(self, nome: str, client: TestClient) -> "DoisMacs":
        self.nome = nome
        pasta = self.tmp_path / f"dados-{nome}"
        pasta.mkdir(exist_ok=True)
        self.mp.setattr(db, "DB_PATH", pasta / "profiles.db")
        self.mp.setattr(db, "DATA_DIR", pasta)
        db.init_db()
        self.mp.setattr(settings_store, "_settings_path", lambda: pasta / "settings.json")
        self.mp.setattr(mac_settings, "default_mac_name", lambda: nome)
        self.chaveiros.setdefault(nome, None)
        return self

    def configurar_servidor(self, client: TestClient) -> None:
        resposta = client.put("/api/servidor", json={"endereco": "servidor-de-teste", "conta": "arquivos"})
        assert resposta.status_code == 200

    def ligar(self, client: TestClient) -> None:
        assert client.put("/api/compartilhamento", json={"ligado": True}).status_code == 200


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


@pytest.fixture()
def mac_a(app_client: TestClient, macs: DoisMacs):
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    return macs


def _criar_perfil(client: TestClient, nome: str, arquivos: dict[str, bytes]) -> tuple[str, Path]:
    perfil = client.post("/api/profiles", json={"name": nome}).json()
    raiz = Path(perfil["user_data_dir"])
    escrever(raiz, arquivos)
    return perfil["id"], raiz


def test_desligado_o_manager_nao_fala_com_o_servidor_nem_com_o_keychain(
    app_client: TestClient, macs: DoisMacs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", app_client)
    visto = pytest.fail
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: visto("falou com o servidor"))
    monkeypatch.setattr(chaveiro, "ler_senha", lambda: visto("falou com o Keychain"))
    monkeypatch.setattr(entrada, "filevault", lambda: visto("olhou o FileVault"))

    situacao = app_client.get("/api/entrada").json()

    assert situacao["ligado"] is False
    assert situacao["abrir_sozinho"] is False
    assert situacao["faixa"] is False
    assert situacao["nome_do_mac"] == "Mac A"


def test_ligado_pela_primeira_vez_abre_sozinho_e_agora_nao_deixa_a_faixa(
    app_client: TestClient, mac_a: DoisMacs
):
    primeira = app_client.get("/api/entrada").json()
    assert primeira["abrir_sozinho"] is True
    assert primeira["faixa"] is False
    assert primeira["filevault"] == "desligado"

    adiada = app_client.post("/api/entrada/adiar").json()
    assert adiada["abrir_sozinho"] is False
    assert adiada["faixa"] is True
    assert app_client.get("/api/entrada").json()["faixa"] is True

    desligou = app_client.put("/api/compartilhamento", json={"ligado": False})
    assert desligou.status_code == 200
    assert app_client.get("/api/entrada").json()["faixa"] is False


def test_o_primeiro_mac_cria_a_senha_e_o_segundo_a_le_sem_digitar_nada(
    app_client: TestClient, macs: DoisMacs
):
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    arquivos = {"Default/Cookies": bytes(range(256)) * 20, "Local State": b"{}"}
    perfil_id, raiz = _criar_perfil(app_client, "Loja A", arquivos)

    primeiro = app_client.post("/api/entrada/senha")
    assert primeiro.status_code == 200
    assert primeiro.json() == {"papel": "primeiro"}
    senha_a = macs.chaveiros["Mac A"]
    assert senha_a and len(senha_a) >= 32
    assert (macs.servidor / "comum" / "senha-restic").read_text() == senha_a
    enviado = app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes")
    assert enviado.status_code == 200

    macs.entrar("Mac B", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    assert macs.chaveiros["Mac B"] is None
    segundo = app_client.post("/api/entrada/senha")
    assert segundo.status_code == 200
    assert segundo.json() == {"papel": "outro"}
    assert macs.chaveiros["Mac B"] == senha_a

    versoes = app_client.get(f"/api/servidor/perfis/{perfil_id}/versoes").json()["versoes"]
    assert [v["versao"] for v in versoes] == [enviado.json()["versao"]]
    baixado = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar").json()
    assert ler_arvore(Path(baixado["pasta"])) == arquivos

    macs.entrar("Mac A", app_client)
    assert ler_arvore(raiz) == arquivos
    assert db.get_profile(perfil_id) is not None
    assert (macs.servidor / "comum" / "senha-restic").read_text() == senha_a


def test_repetir_o_passo_da_senha_nao_cria_outra_nem_muda_o_papel(
    app_client: TestClient, mac_a: DoisMacs
):
    assert app_client.post("/api/entrada/senha").json() == {"papel": "primeiro"}
    senha = mac_a.chaveiros["Mac A"]

    de_novo = app_client.post("/api/entrada/senha")

    assert de_novo.json() == {"papel": "primeiro"}
    assert mac_a.chaveiros["Mac A"] == senha
    assert (mac_a.servidor / "comum" / "senha-restic").read_text() == senha


def test_pasta_com_perfis_e_sem_senha_nao_ganha_senha_nova(
    app_client: TestClient, mac_a: DoisMacs
):
    (mac_a.servidor / "perfis" / "11111111-2222-3333-4444-555555555555").mkdir(parents=True)

    recusa = app_client.post("/api/entrada/senha")

    assert recusa.status_code == 409
    assert "Não vou criar uma senha nova" in recusa.json()["detail"]
    assert mac_a.chaveiros["Mac A"] is None
    assert not (mac_a.servidor / "comum" / "senha-restic").exists()


def test_senha_do_keychain_diferente_da_do_servidor_nao_troca_nada(
    app_client: TestClient, macs: DoisMacs
):
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    app_client.post("/api/entrada/senha")
    senha_a = macs.chaveiros["Mac A"]
    macs.entrar("Mac B", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    macs.chaveiros["Mac B"] = "outra-senha"

    recusa = app_client.post("/api/entrada/senha")

    assert recusa.status_code == 409
    assert "diferente" in recusa.json()["detail"]
    assert macs.chaveiros["Mac B"] == "outra-senha"
    assert (macs.servidor / "comum" / "senha-restic").read_text() == senha_a


def test_reserva_de_outro_mac_sem_senha_pede_para_esperar(app_client: TestClient, mac_a: DoisMacs):
    (mac_a.servidor / "comum" / "senha-restic.reserva").mkdir(parents=True)

    espera = app_client.post("/api/entrada/senha")

    assert espera.status_code == 409
    assert "criando a senha" in espera.json()["detail"]
    assert mac_a.chaveiros["Mac A"] is None


def test_quem_ja_tem_a_senha_no_keychain_termina_o_que_ficou_pela_metade(
    app_client: TestClient, mac_a: DoisMacs
):
    mac_a.chaveiros["Mac A"] = "senha-do-keychain"
    (mac_a.servidor / "comum" / "senha-restic.reserva").mkdir(parents=True)

    feito = app_client.post("/api/entrada/senha")

    assert feito.json() == {"papel": "primeiro"}
    assert (mac_a.servidor / "comum" / "senha-restic").read_text() == "senha-do-keychain"


def test_keychain_que_falha_nao_deixa_o_servidor_preso_nem_com_senha(
    app_client: TestClient, mac_a: DoisMacs
):
    mac_a.falhar_no_chaveiro = True
    falhou = app_client.post("/api/entrada/senha")
    assert falhou.status_code == 409
    assert "Keychain" in falhou.json()["detail"]
    assert not (mac_a.servidor / "comum" / "senha-restic").exists()
    assert not (mac_a.servidor / "comum" / "senha-restic.reserva").exists()

    mac_a.falhar_no_chaveiro = False
    assert app_client.post("/api/entrada/senha").json() == {"papel": "primeiro"}


def test_sem_servidor_preenchido_o_passo_da_senha_diz_o_que_falta(
    app_client: TestClient, macs: DoisMacs
):
    macs.entrar("Mac A", app_client)
    macs.ligar(app_client)

    recusa = app_client.post("/api/entrada/senha")

    assert recusa.status_code == 409
    assert "endereço do servidor" in recusa.json()["detail"]


def test_concluir_pede_a_senha_neste_mac_e_a_tela_pronto_mostra_o_resumo(
    app_client: TestClient, mac_a: DoisMacs
):
    _criar_perfil(app_client, "Loja 1", {"Local State": b"{}"})
    _criar_perfil(app_client, "Loja 2", {"Local State": b"{}"})
    antes = app_client.post("/api/entrada/concluir")
    assert antes.status_code == 409
    assert "senha do restic" in antes.json()["detail"]

    app_client.post("/api/entrada/senha")
    depois = app_client.post("/api/entrada/concluir")
    assert depois.status_code == 200
    assert depois.json()["estado"] == "concluida"
    assert depois.json()["faixa"] is False
    assert depois.json()["abrir_sozinho"] is False

    resumo = app_client.get("/api/entrada/resumo").json()
    assert resumo["nome_do_mac"] == "Mac A"
    assert resumo["servidor"] == {"endereco": "servidor-de-teste", "conta": "arquivos", "conectado": True}
    assert resumo["versao"]["estado"] in {"sem_combinada", "sem_chave", "igual", "difere"}
    assert resumo["perfis_neste_mac"] == 2
    assert resumo["perfis_subindo"] == 0
    assert resumo["perfis_do_outro_mac"] == 0


def test_concluir_com_o_compartilhamento_desligado_e_recusado(app_client: TestClient, macs: DoisMacs):
    macs.entrar("Mac A", app_client)

    recusa = app_client.post("/api/entrada/concluir")

    assert recusa.status_code == 409
    assert "desligado" in recusa.json()["detail"]
    assert app_client.get("/api/entrada").json()["estado"] is None


def test_resumo_com_o_servidor_fora_do_alcance_diz_que_nao_esta_conectado(
    app_client: TestClient, mac_a: DoisMacs
):
    mac_a.servidor.rmdir()

    resumo = app_client.get("/api/entrada/resumo")

    assert resumo.status_code == 200
    assert resumo.json()["servidor"]["conectado"] is False


def test_a_folha_leva_senha_endereco_e_conta_e_nada_mais(app_client: TestClient, mac_a: DoisMacs):
    sem_senha = app_client.get("/api/entrada/folha")
    assert sem_senha.status_code == 409

    app_client.post("/api/entrada/senha")
    folha = app_client.get("/api/entrada/folha").json()

    assert folha == {
        "senha_do_restic": mac_a.chaveiros["Mac A"],
        "endereco": "servidor-de-teste",
        "conta": "arquivos",
    }


def test_o_nome_do_mac_pode_ser_mudado_no_assistente(app_client: TestClient, mac_a: DoisMacs):
    mudou = app_client.put("/api/entrada/nome", json={"nome": "Mac do escritório"})
    assert mudou.status_code == 200
    assert mudou.json() == {"nome_do_mac": "Mac do escritório"}
    assert app_client.get("/api/entrada").json()["nome_do_mac"] == "Mac do escritório"

    longo = app_client.put("/api/entrada/nome", json={"nome": "x" * 80})
    assert longo.status_code == 400
    assert app_client.get("/api/entrada").json()["nome_do_mac"] == "Mac do escritório"


def test_filevault_so_olha_no_mac(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert entrada.filevault() == "desconhecido"
