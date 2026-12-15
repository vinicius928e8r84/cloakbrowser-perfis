import os
import queue
import shutil
import signal
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FORA_DA_COPIA = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".pytest_cache", ".stryker-tmp")
TEMPO_ESGOTADO = -9


def copiar(origem, destino):
    shutil.copytree(origem, destino, symlinks=True, ignore=FORA_DA_COPIA)
    return Path(destino)


def sobrepor(destino, conteudos):
    for caminho, dados in conteudos.items():
        alvo = Path(destino) / caminho
        if dados is None:
            alvo.unlink(missing_ok=True)
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(dados)


def ambiente(extras=None):
    limpo = {nome: valor for nome, valor in os.environ.items() if not nome.startswith(("GIT_", "PORTEIRO_", "COVERAGE_"))}
    limpo["PYTHONDONTWRITEBYTECODE"] = "1"
    limpo.update(extras or {})
    return limpo


def _matar(processo):
    try:
        os.killpg(processo.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        processo.kill()


def rodar(comando, pasta, extras=None, limite=None):
    processo = subprocess.Popen(
        [str(parte) for parte in comando], cwd=pasta, env=ambiente(extras), stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
    )
    try:
        saida, _ = processo.communicate(timeout=limite)
        codigo = processo.returncode
    except subprocess.TimeoutExpired:
        codigo = TEMPO_ESGOTADO
    _matar(processo)
    if codigo == TEMPO_ESGOTADO:
        saida, _ = processo.communicate()
    return codigo, saida.decode("utf-8", errors="replace")


class Bancadas:
    def __init__(self, origem, pasta, quantas):
        self.origem = Path(origem)
        self._pasta = Path(pasta)
        self._livres = queue.Queue()
        self._trava = threading.Lock()
        self._feitas = 0
        self.quantas = max(1, quantas)

    def _pegar(self):
        try:
            return self._livres.get_nowait()
        except queue.Empty:
            with self._trava:
                self._feitas += 1
                numero = self._feitas
            return copiar(self.origem, self._pasta / f"bancada-{numero}")

    def preparar(self):
        prontas = [self._pegar() for _ in range(self.quantas)]
        for bancada in prontas:
            self._livres.put(bancada)

    def cada(self, funcao, itens):
        def servir(item):
            bancada = self._pegar()
            try:
                return funcao(bancada, item)
            finally:
                self._livres.put(bancada)

        with ThreadPoolExecutor(max_workers=self.quantas) as fila:
            return list(fila.map(servir, list(itens)))
