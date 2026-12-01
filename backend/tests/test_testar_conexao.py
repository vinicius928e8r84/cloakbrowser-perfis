from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import servidor_config, servidor_routes
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal

CHAVE = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIChaveDeTesteQueNaoExiste"
ENDERECO = "servidor-de-teste"


def status_da_rede(**do_servidor) -> dict:
    servidor = {
        "HostName": ENDERECO,
        "DNSName": f"{ENDERECO}.rede-de-teste.ts.net.",
        "Online": True,
        "sshHostKeys": [CHAVE],
        **do_servidor,
    }
    return {
        "BackendState": "Running",
        "Self": {"Online": True},
        "Peer": {"nodekey:1": servidor, "nodekey:2": {"HostName": "outro", "Online": True}},
    }


@pytest.fixture()
def configurado(app_client: TestClient, servidor_local: Path):
    resposta = app_client.put(
        "/api/servidor", json={"endereco": ENDERECO, "conta": "conta-de-teste"}
    )
    assert resposta.status_code == 200
    return app_client


def simular_rede(monkeypatch: pytest.MonkeyPatch, status):
    monkeypatch.setattr(servidor_routes, "ler_status_da_rede", lambda: status)


def test_fora_da_rede_manda_entrar_nela(configurado, monkeypatch: pytest.MonkeyPatch):
    simular_rede(monkeypatch, None)

    resposta = configurado.post("/api/servidor/testar-conexao")

    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "fora_da_rede"
    assert "rede privada" in resposta.json()["mensagem"]
    assert "entre" in resposta.json()["mensagem"].lower()
    assert not servidor_config.arquivo_known_hosts().exists()


def test_rede_parada_tambem_conta_como_fora_da_rede(configurado, monkeypatch: pytest.MonkeyPatch):
    simular_rede(monkeypatch, {**status_da_rede(), "BackendState": "Stopped"})

    resposta = configurado.post("/api/servidor/testar-conexao")

    assert resposta.json()["estado"] == "fora_da_rede"


@pytest.mark.parametrize(
    "status",
    [
        status_da_rede(Online=False),
        status_da_rede(sshHostKeys=[]),
        {"BackendState": "Running", "Self": {"Online": True}, "Peer": {}},
    ],
    ids=["servidor desligado", "sem ssh", "servidor fora da lista"],
)
def test_servidor_sem_resposta(configurado, monkeypatch: pytest.MonkeyPatch, status):
    simular_rede(monkeypatch, status)

    resposta = configurado.post("/api/servidor/testar-conexao")

    assert resposta.json()["estado"] == "servidor_sem_resposta"
    assert "servidor" in resposta.json()["mensagem"]
    assert not servidor_config.arquivo_known_hosts().exists()


def test_sftp_de_teste_que_falha_conta_como_servidor_sem_resposta(
    configurado, monkeypatch: pytest.MonkeyPatch
):
    def falhar(self):
        raise ErroDeTransporte("sem resposta")

    simular_rede(monkeypatch, status_da_rede())
    monkeypatch.setattr(TransporteLocal, "testar", falhar)

    resposta = configurado.post("/api/servidor/testar-conexao")

    assert resposta.json()["estado"] == "servidor_sem_resposta"


def test_tudo_certo_escreve_o_known_hosts_com_a_chave_da_rede(
    configurado, monkeypatch: pytest.MonkeyPatch
):
    simular_rede(monkeypatch, status_da_rede())

    resposta = configurado.post("/api/servidor/testar-conexao")

    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "ok"
    linhas = servidor_config.arquivo_known_hosts().read_text().splitlines()
    assert len(linhas) == 1
    nomes, tipo, chave = linhas[0].split(" ")
    assert f"{tipo} {chave}" == CHAVE
    assert ENDERECO in nomes.split(",")
    assert f"{ENDERECO}.rede-de-teste.ts.net" in nomes.split(",")


def test_known_hosts_antigo_e_trocado_pela_chave_de_agora(
    configurado, monkeypatch: pytest.MonkeyPatch
):
    simular_rede(monkeypatch, status_da_rede())
    configurado.post("/api/servidor/testar-conexao")
    outra = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOutraChaveDeTeste"
    simular_rede(monkeypatch, status_da_rede(sshHostKeys=[outra]))

    configurado.post("/api/servidor/testar-conexao")

    conteudo = servidor_config.arquivo_known_hosts().read_text()
    assert outra.split(" ")[1] in conteudo
    assert CHAVE.split(" ")[1] not in conteudo


def test_sem_endereco_ou_conta_pede_para_preencher(
    app_client: TestClient, configuracoes_deste_mac: Path
):
    resposta = app_client.post("/api/servidor/testar-conexao")

    assert resposta.status_code == 409
    assert "endereço do servidor" in resposta.json()["detail"]


def test_endereco_e_conta_ficam_nas_configuracoes_deste_mac(
    app_client: TestClient, configuracoes_deste_mac: Path
):
    app_client.put("/api/servidor", json={"endereco": ENDERECO, "conta": "conta-de-teste"})

    assert app_client.get("/api/servidor").json() == {
        "endereco": ENDERECO,
        "conta": "conta-de-teste",
    }


@pytest.mark.parametrize(
    "campos",
    [{"endereco": "-oProxyCommand=x"}, {"endereco": "a b"}, {"conta": "-x"}, {"conta": "a@b"}],
)
def test_endereco_ou_conta_com_cara_de_opcao_do_ssh_e_recusado(
    app_client: TestClient, configuracoes_deste_mac: Path, campos
):
    resposta = app_client.put("/api/servidor", json=campos)

    assert resposta.status_code == 400
    assert app_client.get("/api/servidor").json() == {"endereco": "", "conta": ""}
