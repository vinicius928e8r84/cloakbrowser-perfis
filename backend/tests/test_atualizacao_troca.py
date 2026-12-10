from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from backend import atualizacao_mac as mac

SERVIDOR = """#!/bin/bash
cd "$(dirname "$0")"
read -r PORTA < porta
exec {python} -c "
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass
http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
" "$PORTA"
"""

SEM_SERVIDOR = "#!/bin/bash\nexit 1\n"

ABRIR = """#!/bin/bash
echo "$1" >> "$ABERTURAS"
nohup "$1/Contents/MacOS/servir" >/dev/null 2>&1 &
"""


ABRIR_QUE_IGNORA_A_PRIMEIRA = """#!/bin/bash
echo "$1" >> "$ABERTURAS"
[ "$(wc -l < "$ABERTURAS")" -le 1 ] && exit 0
nohup "$1/Contents/MacOS/servir" >/dev/null 2>&1 &
"""


def _porta_livre() -> int:
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        return soquete.getsockname()[1]


def _app(raiz: Path, nome: str, marca: str, porta: int, serve: bool) -> Path:
    app = raiz / nome
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "marca").write_text(marca)
    servir = app / "Contents" / "MacOS" / "servir"
    servir.write_text(SERVIDOR.format(python=sys.executable) if serve else SEM_SERVIDOR)
    servir.chmod(0o755)
    (app / "Contents" / "MacOS" / "porta").write_text(str(porta))
    return app


class Cenario:
    def __init__(self, raiz: Path, monkeypatch: pytest.MonkeyPatch, nova_serve: bool, abrir: str = ABRIR):
        self.raiz = raiz
        self.porta = _porta_livre()
        self.app = _app(raiz, "CloakBrowser Manager.app", "antiga", self.porta, True)
        self.nova = _app(raiz / "nova-1.2.0", "CloakBrowser Manager.app", "nova", self.porta, nova_serve)
        self.pasta = mac.pasta_de_trabalho(self.app)
        self.aberturas = raiz / "aberturas.txt"
        falsos = raiz / "falsos"
        falsos.mkdir()
        (falsos / "open").write_text(abrir)
        (falsos / "open").chmod(0o755)
        monkeypatch.setenv("PATH", f"{falsos}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setenv("ABERTURAS", str(self.aberturas))
        self.manager = subprocess.Popen(["sleep", "300"], start_new_session=True)

    def rodar(self) -> None:
        for dono in (self.app, self.nova):
            (dono / "Contents" / "MacOS" / "porta").write_text(str(self.porta))
        mac.aplicar(
            self.app,
            self.nova,
            self.manager.pid,
            abrir=lambda args, **kw: self._esperar(args, kw),
            porta=self.porta,
            extras=("12", "2"),
        )

    def _esperar(self, args, kw):
        feito = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False)
        self.saida = feito
        return feito

    def encerrar(self) -> None:
        for app in (self.app, self.raiz / "nova-1.2.0" / "CloakBrowser Manager.app"):
            subprocess.run(["pkill", "-f", str(app / "Contents/MacOS")], check=False)
        subprocess.run(["pkill", "-f", f"http.server.HTTPServer.*{self.porta}"], check=False)
        try:
            os.kill(self.manager.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.manager.wait()


@pytest.fixture()
def cenario_bom(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cenario = Cenario(tmp_path, monkeypatch, nova_serve=True)
    yield cenario
    cenario.encerrar()


@pytest.fixture()
def cenario_ruim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cenario = Cenario(tmp_path, monkeypatch, nova_serve=False)
    yield cenario
    cenario.encerrar()


@pytest.mark.skipif(sys.platform == "win32", reason="o roteiro de troca é do Mac")
def test_troca_espera_o_manager_sair_coloca_o_app_novo_e_abre(cenario_bom: Cenario):
    cenario_bom.rodar()

    assert cenario_bom.saida.returncode == 0, cenario_bom.saida.stderr
    assert (cenario_bom.app / "marca").read_text() == "nova"
    assert not cenario_bom.pasta.joinpath("app-antigo").exists()
    assert not (cenario_bom.raiz / "nova-1.2.0" / "CloakBrowser Manager.app").exists()
    assert cenario_bom.aberturas.read_text().splitlines() == [str(cenario_bom.app)]
    assert cenario_bom.manager.poll() is not None


@pytest.mark.skipif(sys.platform == "win32", reason="o roteiro de troca é do Mac")
def test_app_novo_que_nao_sobe_volta_para_o_antigo_e_o_abre(cenario_ruim: Cenario):
    cenario_ruim.rodar()

    assert cenario_ruim.saida.returncode == 2
    assert (cenario_ruim.app / "marca").read_text() == "antiga"
    assert (cenario_ruim.pasta / "app-antigo").exists() is False
    aberturas = cenario_ruim.aberturas.read_text().splitlines()
    assert set(aberturas) == {str(cenario_ruim.app)} and len(aberturas) >= 2
    assert (cenario_ruim.raiz / "nova-1.2.0" / "CloakBrowser Manager.app.falhou" / "marca").read_text() == "nova"


@pytest.mark.skipif(sys.platform == "win32", reason="o roteiro de troca é do Mac")
def test_open_que_nao_abre_nada_logo_depois_da_saida_do_antigo_e_repetido(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cenario = Cenario(tmp_path, monkeypatch, nova_serve=True, abrir=ABRIR_QUE_IGNORA_A_PRIMEIRA)
    try:
        cenario.rodar()
    finally:
        cenario.encerrar()

    assert cenario.saida.returncode == 0, cenario.saida.stderr
    assert (cenario.app / "marca").read_text() == "nova"
    assert len(cenario.aberturas.read_text().splitlines()) == 2


@pytest.mark.skipif(sys.platform == "win32", reason="o roteiro de troca é do Mac")
def test_o_roteiro_roda_solto_do_processo_que_o_chamou(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cenario = Cenario(tmp_path, monkeypatch, nova_serve=True)
    chamadas = []
    try:
        mac.aplicar(cenario.app, cenario.nova, cenario.manager.pid, abrir=lambda args, **kw: chamadas.append((args, kw)))
    finally:
        cenario.encerrar()
    args, kw = chamadas[0]
    assert kw["start_new_session"] is True
    assert args[:2] == ["/bin/bash", str(cenario.pasta / "trocar.sh")]
    assert args[2:7] == [str(cenario.manager.pid), str(cenario.app), str(cenario.nova), str(cenario.pasta / "app-antigo"), "8080"]
    assert (cenario.pasta / "trocar.sh").stat().st_mode & 0o700 == 0o700
