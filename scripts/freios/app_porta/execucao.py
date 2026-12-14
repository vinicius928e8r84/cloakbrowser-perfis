import os
import signal
import subprocess
import tempfile
from pathlib import Path

BYTES_DA_SAIDA = 400000
PATH_FIXO = "/usr/local/bin:/usr/bin:/bin"
ESTOUROU = 124


def ambiente_limpo(casa, pastas_do_path=(), extras=None):
    path = ":".join([*map(str, pastas_do_path), PATH_FIXO])
    ambiente = {
        "PATH": path,
        "HOME": str(casa),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "NO_COLOR": "1",
        "CI": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    ambiente.update(extras or {})
    return ambiente


def fim_do_arquivo(arquivo):
    tamanho = arquivo.seek(0, os.SEEK_END)
    arquivo.seek(max(0, tamanho - BYTES_DA_SAIDA))
    return arquivo.read().decode("utf-8", errors="replace")


def rodar(comando, cwd, env, limite):
    with tempfile.TemporaryFile() as saida:
        processo = subprocess.Popen(
            comando, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            codigo = processo.wait(timeout=limite)
            aviso = ""
        except subprocess.TimeoutExpired:
            os.killpg(processo.pid, signal.SIGKILL)
            processo.wait()
            codigo = ESTOUROU
            aviso = f"\n✗ passou de {limite} s e foi interrompido\n"
        return codigo, fim_do_arquivo(saida) + aviso


def tirar_links_simbolicos(raiz):
    tirados = []
    for pasta, nomes_de_pastas, nomes in os.walk(raiz):
        if ".git" in nomes_de_pastas:
            nomes_de_pastas.remove(".git")
        for nome in [*nomes, *nomes_de_pastas]:
            caminho = Path(pasta) / nome
            if caminho.is_symlink():
                caminho.unlink()
                tirados.append(str(caminho.relative_to(raiz)))
    return tirados
