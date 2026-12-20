from __future__ import annotations

import datetime
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import inventario

PASTA = Path(__file__).parent
ARQUIVOS = {
    "/": ("pagina.html", "text/html; charset=utf-8"),
    "/coletor.js": ("coletor.js", "text/javascript; charset=utf-8"),
}
LIMITE_DO_CORPO = 2_000_000


class ColetorLocal(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, rotulo: str, endereco: tuple[str, int] = ("127.0.0.1", 0)):
        super().__init__(endereco, _Pedido)
        self.rotulo = rotulo
        self.cabecalhos: dict[str, Any] = {}
        self.inventario: dict[str, Any] | None = None
        self.pronto = threading.Event()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/"

    def esperar(self, segundos: float) -> dict[str, Any] | None:
        return self.inventario if self.pronto.wait(segundos) else None


class _Pedido(BaseHTTPRequestHandler):
    server: ColetorLocal

    def log_message(self, *_: Any) -> None:
        return

    def _responder(self, codigo: int, tipo: str, corpo: bytes) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self) -> None:
        caminho = self.path.split("?", 1)[0]
        if caminho not in ARQUIVOS:
            self._responder(404, "text/plain", b"nao achei")
            return
        nome, tipo = ARQUIVOS[caminho]
        if caminho == "/":
            self.server.cabecalhos = inventario.cabecalhos_do_site(list(self.headers.items()))
        self._responder(200, tipo, (PASTA / nome).read_bytes())

    def do_POST(self) -> None:
        tamanho = int(self.headers.get("Content-Length") or 0)
        if self.path != "/resultado" or not 0 < tamanho <= LIMITE_DO_CORPO:
            self._responder(400, "text/plain", b"pedido recusado")
            return
        try:
            coletado = json.loads(self.rfile.read(tamanho))
        except ValueError:
            self._responder(400, "text/plain", b"json invalido")
            return
        quando = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        self.server.inventario = inventario.montar(coletado, self.server.cabecalhos, self.server.rotulo, quando)
        self._responder(200, "application/json", json.dumps(self.server.inventario).encode("utf-8"))
        self.server.pronto.set()
