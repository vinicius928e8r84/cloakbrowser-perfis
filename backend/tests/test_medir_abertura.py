from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.medicao import medir_abertura as medicao

PASTA_A = Path("/tmp/perfil-a")
PASTA_B = Path("/tmp/perfil-a-outro")
PS = f"""\
 100     1  50000 /x/Chromium.app/Contents/MacOS/Chromium --user-data-dir={PASTA_A} --fingerprint=1
 101   100  30000 /x/Chromium Helper (Renderer) --type=renderer --user-data-dir={PASTA_A}
 102   101  10240 /x/Chromium Helper (GPU) --type=gpu
 200     1  90000 /x/Chromium.app/Contents/MacOS/Chromium --user-data-dir={PASTA_B}
 300     1  70000 /usr/bin/python3 servidor.py
"""


def test_memoria_conta_so_a_arvore_do_perfil_pedido():
    processos = medicao.ler_processos(PS)
    n, mb = medicao.memoria_do_perfil(processos, PASTA_A)
    assert n == 3
    assert mb == pytest.approx((50000 + 30000 + 10240) / 1024)


def test_memoria_sem_navegador_aberto_e_zero():
    assert medicao.memoria_do_perfil(medicao.ler_processos(PS), Path("/tmp/nada")) == (0, 0)


def test_recusa_pasta_de_teste_dentro_dos_dados_do_manager(tmp_path):
    dados = tmp_path / "dados"
    (dados / "teste").mkdir(parents=True)
    with pytest.raises(medicao.Recusa):
        medicao.confirmar_pasta_de_teste(dados / "teste", dados)
    with pytest.raises(medicao.Recusa):
        medicao.confirmar_pasta_de_teste(tmp_path, dados)
    medicao.confirmar_pasta_de_teste(tmp_path / "outra", dados)


def test_relatorio_em_portugues_com_mediana():
    medidas = [
        {"segundos": 2.0, "processos": 10, "mb": 400.0},
        {"segundos": 4.0, "processos": 12, "mb": 600.0},
        {"segundos": 3.0, "processos": 11, "mb": 500.0},
    ]
    texto = "\n".join(medicao.formatar(medidas, {"navegador": "145.0", "macos": "15.6", "chip": "Apple M2"}, 30))
    assert "Rodada 2: abriu em 4.0 s; com a janela 30 s depois: 12 processos, 600 MB" in texto
    assert "Mediana: abrir 3.0 s; memória 500 MB" in texto
    assert "Navegador: 145.0" in texto
    assert "Baixar o perfil: não medido" in texto


class GerenteFalso:
    def __init__(self):
        self.parados = []

    async def launch(self, perfil):
        pagina = SimpleNamespace(wait_for_load_state=lambda estado: asyncio.sleep(0))
        return SimpleNamespace(context=SimpleNamespace(pages=[pagina]), cdp_port=1)

    async def stop(self, perfil_id):
        self.parados.append(perfil_id)


def test_medir_uma_vez_fecha_o_perfil_mesmo_se_a_leitura_falha(monkeypatch):
    def falha(_):
        raise RuntimeError("ps quebrou")

    monkeypatch.setattr(medicao, "ler_processos", falha)
    monkeypatch.setattr(medicao, "_ler_comando", lambda _: "")
    gerente = GerenteFalso()
    perfil = {"id": "p", "user_data_dir": "/tmp/p"}
    with pytest.raises(RuntimeError):
        asyncio.run(medicao.medir_uma_vez(gerente, perfil, 0))
    assert gerente.parados == ["p"]


def test_medir_uma_vez_devolve_tempo_processos_e_memoria(monkeypatch):
    monkeypatch.setattr(medicao, "_ler_comando", lambda _: PS)
    monkeypatch.setattr(medicao, "_versao_do_navegador", lambda porta: "145.0")
    gerente = GerenteFalso()
    perfil = {"id": "p", "user_data_dir": str(PASTA_A)}
    medida = asyncio.run(medicao.medir_uma_vez(gerente, perfil, 0))
    assert medida["processos"] == 3 and medida["navegador"] == "145.0"
    assert medida["segundos"] >= 0
    assert gerente.parados == ["p"]


def _como_mac(monkeypatch, tmp_path):
    dados = tmp_path / "dados-do-manager"
    dados.mkdir()
    (dados / "profiles.db").write_text("banco de uso")
    monkeypatch.setenv("CLOAKBROWSER_MANAGER_DATA_DIR", str(dados))
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr("tempfile.tempdir", None)
    monkeypatch.setattr("backend.runtime.detect_host_os", lambda *a: "macos")
    monkeypatch.setattr(medicao, "_garantir_navegador_ja_instalado", lambda: None)
    monkeypatch.setattr(medicao, "_garantir_chave", lambda: None)
    return dados


def test_principal_imprime_remove_a_pasta_de_teste_e_nao_toca_nos_dados(monkeypatch, tmp_path, capsys):
    dados = _como_mac(monkeypatch, tmp_path)
    vistas = []

    async def medir_falso(rodadas, espera, pasta):
        vistas.append(pasta)
        (pasta / "perfil-de-medicao").mkdir()
        return ["Rodada 1: abriu em 1.0 s"]

    monkeypatch.setattr(medicao, "medir", medir_falso)
    assert medicao.principal(["--espera", "0"]) == 0
    assert "Rodada 1: abriu em 1.0 s" in capsys.readouterr().out
    assert not vistas[0].exists()
    assert dados not in vistas[0].parents and sorted(p.name for p in dados.iterdir()) == ["profiles.db"]
    assert (dados / "profiles.db").read_text() == "banco de uso"


def test_principal_recusa_fora_do_mac_sem_abrir_nada(monkeypatch, tmp_path, capsys):
    _como_mac(monkeypatch, tmp_path)
    monkeypatch.setattr("backend.runtime.detect_host_os", lambda *a: "linux")

    async def nao_deve_rodar(*a):
        raise AssertionError("abriu o navegador")

    monkeypatch.setattr(medicao, "medir", nao_deve_rodar)
    assert medicao.principal([]) == 2
    assert "não é um Mac" in capsys.readouterr().err


def test_principal_mostra_o_motivo_e_remove_a_pasta_quando_a_abertura_falha(monkeypatch, tmp_path, capsys):
    _como_mac(monkeypatch, tmp_path)
    pastas = []

    async def quebra(rodadas, espera, pasta):
        pastas.append(pasta)
        raise RuntimeError("licença negada")

    monkeypatch.setattr(medicao, "medir", quebra)
    assert medicao.principal([]) == 1
    assert "licença negada" in capsys.readouterr().err
    assert not pastas[0].exists()


def test_recusa_caminho_do_navegador_que_nao_existe(monkeypatch, tmp_path):
    monkeypatch.setenv("CLOAKBROWSER_AUTO_UPDATE", "true")
    monkeypatch.setenv("CLOAKBROWSER_BINARY_PATH", str(tmp_path / "nao-existe"))
    with pytest.raises(medicao.Recusa):
        medicao._garantir_navegador_ja_instalado()
    arquivo = tmp_path / "Chromium"
    arquivo.write_text("")
    monkeypatch.setenv("CLOAKBROWSER_BINARY_PATH", str(arquivo))
    medicao._garantir_navegador_ja_instalado()
    assert medicao.os.environ["CLOAKBROWSER_AUTO_UPDATE"] == "false"


def test_recusa_sem_chave_de_licenca(monkeypatch):
    monkeypatch.delenv("CLOAKBROWSER_LICENSE_KEY", raising=False)
    licenca = pytest.importorskip("cloakbrowser.license")
    monkeypatch.setattr(licenca, "resolve_license_key", lambda chave=None: None)
    with pytest.raises(medicao.Recusa, match="chave de licença"):
        medicao._garantir_chave()
