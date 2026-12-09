from __future__ import annotations

import hashlib
import json
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from backend import atualizacao_mac as mac
from backend import atualizacao_release as release
from backend.atualizacao_release import AtualizacaoRecusada

VERSAO = "1.2.0"
NOME = f"CloakBrowser-Manager-v{VERSAO}-universal.dmg"
CONTEUDO = b"conteudo-do-dmg" * 1000
SOMA = hashlib.sha256(CONTEUDO).hexdigest()


class Github:
    def __init__(self, conteudo: bytes = CONTEUDO, soma_publicada: str = SOMA, digest: str | None = None, assets=None):
        self.conteudo = conteudo
        self.pedidos: list[str] = []
        self.soma_publicada = soma_publicada
        self.digest = f"sha256:{SOMA}" if digest is None else digest
        self.assets = assets
        self.prerelease = False

    def _lancamento(self) -> dict:
        assets = [
            {"name": NOME, "size": len(self.conteudo), "browser_download_url": "https://x/dmg", "digest": self.digest},
            {"name": "SHA256SUMS", "size": 100, "browser_download_url": "https://x/somas"},
        ]
        return {"tag_name": f"v{VERSAO}", "prerelease": self.prerelease, "assets": self.assets or assets}

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if url.endswith("/latest") or url.endswith(f"/tags/v{VERSAO}"):
            return httpx.Response(200, content=json.dumps(self._lancamento()).encode())
        if url == "https://x/somas":
            return httpx.Response(200, text=f"{self.soma_publicada}  {NOME}\n")
        if url == "https://x/dmg":
            return httpx.Response(200, content=self.conteudo)
        return httpx.Response(404)

    def cliente(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


def test_ordem_das_versoes_do_manager():
    assert release.mais_nova("1.10.0", "1.9.9")
    assert release.mais_nova("v1.2.0", "1.1.9")
    assert release.mais_nova("1.2.0", "1.2.0-teste.3")
    assert not release.mais_nova("1.2.0-teste.3", "1.2.0")
    assert release.mais_nova("1.2.0-teste.2", "1.2.0-teste.1")
    assert not release.mais_nova("1.2.0", "1.2.0")


@pytest.mark.parametrize("ruim", [None, "", "dev", "abc1234", "1.2", "1.2.0; rm -rf /", "../1.2.0", "1.2.0-beta"])
def test_versao_que_nao_e_do_manager_nunca_atualiza(ruim):
    assert not release.versao_valida(ruim)
    assert not release.mais_nova("9.9.9", ruim)
    assert not release.mais_nova(ruim, "1.0.0")


def test_baixa_e_confere_o_sha256_publicado(tmp_path: Path):
    github = Github()
    with github.cliente() as cliente:
        lancamento = release.lancamento_da_versao(VERSAO, cliente)
        visto = []
        soma = release.baixar_conferido(lancamento, tmp_path / "x" / f"{VERSAO}.dmg", cliente, lambda a, b: visto.append(a))
    assert soma == SOMA
    assert (tmp_path / "x" / f"{VERSAO}.dmg").read_bytes() == CONTEUDO
    assert not list((tmp_path / "x").glob("*.parte"))
    assert visto and visto[-1] == len(CONTEUDO)


def test_arquivo_adulterado_e_apagado_e_nao_tenta_de_novo(tmp_path: Path):
    github = Github(conteudo=CONTEUDO + b"x")
    with github.cliente() as cliente:
        lancamento = release.lancamento_da_versao(VERSAO, cliente)
        with pytest.raises(AtualizacaoRecusada) as erro:
            release.baixar_conferido(lancamento, tmp_path / "a.dmg", cliente)
    assert erro.value.definitiva
    assert "não bate com o SHA-256 publicado" in erro.value.mensagem
    assert list(tmp_path.iterdir()) == []


def test_soma_do_sums_diferente_da_do_github_recusa_antes_de_baixar(tmp_path: Path):
    github = Github(soma_publicada="0" * 64)
    with github.cliente() as cliente:
        lancamento = release.lancamento_da_versao(VERSAO, cliente)
        with pytest.raises(AtualizacaoRecusada) as erro:
            release.baixar_conferido(lancamento, tmp_path / "a.dmg", cliente)
    assert erro.value.definitiva
    assert "https://x/dmg" not in github.pedidos
    assert list(tmp_path.iterdir()) == []


def test_sem_sha256sums_ou_sem_o_dmg_no_lancamento_nao_atualiza():
    so_o_dmg = [{"name": NOME, "browser_download_url": "https://x/dmg"}]
    with Github(assets=so_o_dmg).cliente() as cliente:
        with pytest.raises(AtualizacaoRecusada) as erro:
            release.lancamento_da_versao(VERSAO, cliente)
    assert erro.value.definitiva and "SHA256SUMS" in erro.value.mensagem


def test_sums_que_nao_lista_o_dmg_nao_atualiza(tmp_path: Path):
    with Github().cliente() as cliente:
        lancamento = release.lancamento_da_versao(VERSAO, cliente)
        outro = release.Lancamento(**{**lancamento.__dict__, "nome_do_dmg": "outro.dmg"})
        with pytest.raises(AtualizacaoRecusada) as erro:
            release.baixar_conferido(outro, tmp_path / "a.dmg", cliente)
    assert "não lista" in erro.value.mensagem


def test_arquivo_maior_que_o_limite_e_cortado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(release, "TAMANHO_MAXIMO", 100)
    with Github().cliente() as cliente:
        lancamento = release.lancamento_da_versao(VERSAO, cliente)
        with pytest.raises(AtualizacaoRecusada):
            release.baixar_conferido(lancamento, tmp_path / "a.dmg", cliente)
    assert list(tmp_path.iterdir()) == []


def test_pre_lancamento_nao_conta_como_o_ultimo():
    github = Github()
    github.prerelease = True
    with github.cliente() as cliente:
        assert release.ultimo_lancamento(cliente) is None
    github.prerelease = False
    with github.cliente() as cliente:
        assert release.ultimo_lancamento(cliente).versao == VERSAO


def test_github_fora_do_ar_e_erro_passageiro():
    cliente = httpx.Client(transport=httpx.MockTransport(lambda p: httpx.Response(503)))
    with cliente, pytest.raises(AtualizacaoRecusada) as erro:
        release.ultimo_lancamento(cliente)
    assert not erro.value.definitiva


def _app_falso(raiz: Path, versao: str = VERSAO, identificador: str = mac.IDENTIFICADOR) -> Path:
    app = raiz / mac.NOME_DO_APP
    (app / "Contents" / "Resources" / "backend").mkdir(parents=True)
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": identificador}))
    (app / "Contents" / "Resources" / "backend" / "version.txt").write_text(f"v{versao}")
    return app


class Ferramentas:
    def __init__(self, falhar: str | None = None, dmg: Path | None = None):
        self.chamadas: list[list[str]] = []
        self.falhar = falhar
        self.dmg = dmg

    def __call__(self, args: list[str], limite: int = 600):
        self.chamadas.append(args)
        if args[0] == self.falhar:
            return subprocess.CompletedProcess(args, 1, "", "deu ruim")
        if args[0] == "hdiutil" and args[1] == "attach":
            _app_falso(Path(args[args.index("-mountpoint") + 1]))
        if args[0] == "ditto":
            shutil.copytree(args[1], args[2], symlinks=True)
        return subprocess.CompletedProcess(args, 0, "", "")

    def nomes(self) -> list[str]:
        return [" ".join(a[:2]) if a[0] == "hdiutil" else a[0] for a in self.chamadas]


@pytest.mark.skipif(sys.platform == "win32", reason="o caminho do app é do Mac")
def test_app_instalado_so_no_mac_dentro_de_um_app_empacotado():
    exe = "/Applications/CloakBrowser Manager.app/Contents/MacOS/CloakBrowser Manager"
    assert mac.app_instalado(exe, True, "darwin") == Path("/Applications/CloakBrowser Manager.app")
    assert mac.app_instalado(exe, False, "darwin") is None
    assert mac.app_instalado(exe, True, "linux") is None
    assert mac.app_instalado("/usr/bin/python3", True, "darwin") is None


@pytest.mark.parametrize(
    "caminho", ["/Volumes/CloakBrowser Manager/CloakBrowser Manager.app", "/private/var/AppTranslocation/X/d/CB.app"]
)
def test_app_rodando_do_dmg_ou_transladado_nao_se_atualiza(caminho: str):
    with pytest.raises(AtualizacaoRecusada) as erro:
        mac.conferir_instalacao(Path(caminho))
    assert "Applications" in erro.value.mensagem


def test_pasta_sem_escrita_nao_se_atualiza(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(mac.os, "access", lambda *_: False)
    with pytest.raises(AtualizacaoRecusada) as erro:
        mac.conferir_instalacao(tmp_path / mac.NOME_DO_APP)
    assert "permissão" in erro.value.mensagem


def test_extrai_o_app_do_dmg_e_sempre_desmonta(tmp_path: Path):
    ferramentas = Ferramentas()
    destino = mac.extrair_do_dmg(tmp_path / "a.dmg", tmp_path / "nova" / mac.NOME_DO_APP, ferramentas)
    assert (destino / "Contents" / "Info.plist").is_file()
    assert ferramentas.nomes() == ["hdiutil attach", "ditto", "hdiutil detach"]
    assert "-readonly" in ferramentas.chamadas[0] and "-nobrowse" in ferramentas.chamadas[0]


def test_falha_ao_copiar_desmonta_e_nao_deixa_app_pela_metade(tmp_path: Path):
    ferramentas = Ferramentas(falhar="ditto")
    with pytest.raises(AtualizacaoRecusada):
        mac.extrair_do_dmg(tmp_path / "a.dmg", tmp_path / "nova" / mac.NOME_DO_APP, ferramentas)
    assert ferramentas.nomes()[-1] == "hdiutil detach"
    assert not (tmp_path / "nova" / mac.NOME_DO_APP).exists()


def test_app_novo_confere_identificador_versao_e_assinatura(tmp_path: Path):
    ferramentas = Ferramentas()
    mac.conferir_app(_app_falso(tmp_path), VERSAO, ferramentas)
    assert ["codesign", "--verify", "--deep", "--strict"] == ferramentas.chamadas[0][:4]
    assert ferramentas.chamadas[1][:3] == ["xattr", "-dr", "com.apple.quarantine"]


def test_app_com_outro_identificador_outra_versao_ou_assinatura_ruim_e_recusado(tmp_path: Path):
    with pytest.raises(AtualizacaoRecusada) as erro:
        mac.conferir_app(_app_falso(tmp_path / "a", identificador="com.outro"), VERSAO, Ferramentas())
    assert "não é o CloakBrowser Manager" in erro.value.mensagem
    with pytest.raises(AtualizacaoRecusada) as erro:
        mac.conferir_app(_app_falso(tmp_path / "b", versao="1.1.0"), VERSAO, Ferramentas())
    assert "1.1.0" in erro.value.mensagem and "esperado era 1.2.0" in erro.value.mensagem
    ferramentas = Ferramentas(falhar="codesign")
    with pytest.raises(AtualizacaoRecusada) as erro:
        mac.conferir_app(_app_falso(tmp_path / "c"), VERSAO, ferramentas)
    assert erro.value.definitiva and "assinatura" in erro.value.mensagem
    assert not any(c[0] == "xattr" for c in ferramentas.chamadas)
    with pytest.raises(AtualizacaoRecusada):
        mac.conferir_app(tmp_path / "nao-existe", VERSAO, Ferramentas())
    with pytest.raises(AtualizacaoRecusada):
        mac.conferir_app(_app_falso(tmp_path / "d"), "1.2.0; rm -rf /", Ferramentas())


def test_limpar_restos_guarda_so_a_versao_pedida(tmp_path: Path):
    app = tmp_path / mac.NOME_DO_APP
    pasta = mac.pasta_de_trabalho(app)
    for nome in ("nova-1.1.0", "nova-1.2.0", "app-antigo", "baixado"):
        (pasta / nome).mkdir(parents=True)
    (pasta / "trocar.log").write_text("x")
    mac.limpar_restos(app, manter="1.2.0")
    assert sorted(p.name for p in pasta.iterdir()) == ["nova-1.2.0", "trocar.log"]
    mac.limpar_restos(app)
    assert sorted(p.name for p in pasta.iterdir()) == ["trocar.log"]
