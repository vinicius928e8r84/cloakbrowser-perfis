import hashlib

import httpx
import pytest
from fastapi import HTTPException

from backend import atualizacao as atual
from backend import atualizacao_release as release
from backend import canais_atualizacao as canais
from scripts.publicar_clocap import REPO, preparar


def pacote(v, **extra):
    return {"tag_name": f"v{v}", "prerelease": "-teste." in v, "assets": [
        {"name": f"CloakBrowser-Manager-v{v}-universal.dmg"}, {"name": "SHA256SUMS"}], **extra}


def test_separa_estavel_beta_e_arquivos():
    dados = [pacote("3.0.0", draft=True), pacote("2.1.0", assets=[]), pacote("1.9.0"),
             pacote("1.10.0", body="[obrigatoria]\nCorreções"), pacote("2.0.0-teste.1"), pacote("4.0.0", prerelease=True)]

    def resposta(req):
        assert REPO == release.REPOSITORIO and REPO in str(req.url)
        return httpx.Response(200, json=dados)

    with httpx.Client(transport=httpx.MockTransport(resposta)) as cliente:
        normal = canais.consultar(cliente, False, "darwin")
        assert normal.versao == "1.10.0" and normal.obrigatoria and normal.notas == "Correções"
        assert canais.consultar(cliente, True, "darwin").versao == "2.0.0-teste.1"
        assert canais.consultar(cliente, True, "win32") is None
        assert canais.consultar(cliente, False, "linux") is None


@pytest.mark.parametrize(("sistema", "nome"), [("win32", "CloakBrowser-Manager-1.2.3-setup.exe"), ("linux", "Clocap-1.2.3-linux.tar.gz")])
def test_pacote_manual(sistema, nome):
    dados = [pacote("1.2.3", assets=[{"name": nome}, {"name": "SHA256SUMS"}])]
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=dados))) as cliente:
        assert canais.consultar(cliente, False, sistema).url.endswith("/v1.2.3/" + nome)


def test_mac_so_recebe_pacote_compativel(monkeypatch):
    nome = "CloakBrowser-Manager-v1.0.3-arm64.dmg"
    dados = [pacote("1.0.3", assets=[{"name": nome}, {"name": "SHA256SUMS"}])]
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=dados))) as cliente:
        monkeypatch.setattr(release.platform, "machine", lambda: "x86_64")
        assert canais.consultar(cliente, False, "darwin") is None
        monkeypatch.setattr(release.platform, "machine", lambda: "arm64")
        assert canais.consultar(cliente, False, "darwin").url.endswith(nome)
        assert release.nome_mac("1.0.3", {nome}) == nome


def test_vinicius_apenas_consulta(monkeypatch):
    def responder(cliente, url):
        assert release.VINICIUS in url and "/commits?" in url
        return httpx.Response(200, json=[{"sha": "a" * 40, "commit": {"message": "Mudança\nDetalhe"}}])

    monkeypatch.setattr(release, "_pedir", responder)
    info = canais.vinicius()
    assert info["notas"] == "Mudança" and info["url"].endswith("/commits/main")
    assert release.VINICIUS not in release.API


@pytest.fixture()
def instalado(monkeypatch, tmp_db, tmp_path):
    chamadas = []
    monkeypatch.setattr(canais, "distribuido", lambda: True)
    monkeypatch.setattr(atual.versao_combinada, "ligado", lambda: False)
    monkeypatch.setattr(atual.versao_combinada, "versao_do_manager", lambda: "1.0.0")
    monkeypatch.setattr(atual.mac, "app_instalado", lambda: tmp_path)
    monkeypatch.setattr(atual.mac, "conferir_instalacao", lambda app: None)
    monkeypatch.setattr(atual, "_preparar", lambda versao, *_: chamadas.append(versao))
    monkeypatch.setattr(atual, "motivo_de_espera", lambda: "há perfil aberto")
    monkeypatch.setattr(atual, "_oferta", None)
    monkeypatch.setattr(atual, "_autorizada", None)
    monkeypatch.setattr(atual, "_tentar_depois", {})
    monkeypatch.setattr(atual, "_tarefa", None)
    atual._zerar()
    atual.definir_automatica(False)
    yield chamadas
    atual._zerar()


@pytest.mark.parametrize("obrigatoria", [True, False])
async def test_sem_tailscale_espera_perfis_e_respeita_escolha(instalado, monkeypatch, obrigatoria):
    oferta = canais.Oferta("1.2.0", "Melhorias", obrigatoria, "", False)
    monkeypatch.setattr(atual, "_consultar", lambda: oferta)
    await atual.ciclo()
    assert atual.estado()["oferta"]["versao"] == "1.2.0"
    if not obrigatoria:
        assert not instalado
        with pytest.raises(HTTPException):
            atual.instalar("1.2.1")
        atual.instalar("1.2.0")
        await atual._tarefa
    assert instalado == ["1.2.0"]
    assert atual.estado()["manager"]["fase"] == "pronta"


async def test_sair_do_beta_descarta_pacote_pendente(instalado, monkeypatch):
    canais.guardar_beta(True)
    atual.definir_automatica(True)
    oferta = canais.Oferta("1.1.0-teste.2", "", False, "", True)
    monkeypatch.setattr(atual, "_consultar", lambda: oferta if canais.beta() else None)
    await atual.ciclo()
    assert atual._pronta == oferta.versao
    atual.mudar_beta(False)
    await atual._tarefa
    assert not canais.beta() and not atual._pronta and not atual.estado()["oferta"]


def test_publicacao_envia_apenas_pacote_e_soma(tmp_path):
    origem = tmp_path / "build"
    origem.mkdir()
    (origem / "privado.txt").write_text("ignorar")
    nome = "CloakBrowser-Manager-v1.0.0-teste.2-universal.dmg"
    (origem / nome).write_bytes(b"app")
    cmd = preparar("1.0.0-teste.2", origem, tmp_path, "Nova versão", True)
    assert "--prerelease" in cmd and REPO in cmd and release.VINICIUS not in cmd
    assert cmd[-2:] == [str(tmp_path / "SHA256SUMS"), str(origem / nome)]
    assert (tmp_path / "SHA256SUMS").read_text() == f"{hashlib.sha256(b'app').hexdigest()}  {nome}\n"
    assert (tmp_path / "notas.md").read_text().startswith(canais.OBRIGATORIA)
