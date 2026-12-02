from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_DOS_SCRIPTS = RAIZ / "scripts" / "socio"
SERVIDOR = "servidor-teste"
CONTA = "conta-teste"
ADMIN = "admin-teste"
BASH = "/bin/bash" if Path("/bin/bash").exists() else "bash"

FAKE_SSH = '''
import json, os, socket, sys, time

cenario = json.loads(os.environ.get("CB_FAKE", "{}"))
argv = sys.argv[1:]
with open(os.environ["CB_FAKE_LOG"], "a") as log:
    log.write(json.dumps(["ssh"] + argv) + "\\n")

def sair(texto, codigo, saida=sys.stderr):
    saida.write(texto + "\\n")
    saida.flush()
    sys.exit(codigo)

opcoes, tunel, tty, alvo, comando = [], None, False, None, []
i = 0
while i < len(argv):
    a = argv[i]
    if a in ("-o", "-F"):
        opcoes.append(argv[i + 1]); i += 2; continue
    if a in ("-L", "-R"):
        tunel = (a, argv[i + 1]); i += 2; continue
    if a == "-tt":
        tty = True
    elif a == "-N":
        pass
    elif alvo is None:
        alvo = a
    else:
        comando.append(a)
    i += 1

usuario, _, host = alvo.partition("@")
if cenario.get("rede"):
    sair("ssh: connect to host %s port 22: Operation timed out" % host, 255)
if cenario.get("exige_chave") and "PubkeyAuthentication=no" in opcoes:
    sair("%s@%s: Permission denied (publickey)." % (usuario, host), 255)
if usuario != os.environ["CB_FAKE_CONTA"]:
    if cenario.get("admin") == "aceita":
        print("CBOKFIM"); sys.exit(0)
    sair('tailscale: tailnet policy does not permit you to SSH as user "%s"\\n'
         "Connection closed by 192.0.2.7 port 22" % usuario, 255)

def servir(porta, modo):
    servidor = socket.socket()
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("127.0.0.1", porta))
    servidor.listen(5)
    while True:
        conexao, _ = servidor.accept()
        if modo == "aceita":
            conexao.sendall(b"SSH-2.0-fake\\r\\n")
        elif modo == "aceita_sem_destino":
            sys.stderr.write("channel 2: open failed: connect failed: Connection refused\\n")
            sys.stderr.flush()
        else:
            sys.stderr.write("channel 2: open failed: administratively prohibited: open failed\\n")
            sys.stderr.flush()
        time.sleep(0.2)
        conexao.close()

if tunel:
    modo = cenario.get(tunel[0][1], "recusa")
    porta = int(tunel[1].split(":")[0])
    if tunel[0] == "-R":
        if modo == "recusa":
            sair("Error: remote port forwarding failed for listen port %d" % porta, 255)
        time.sleep(120)
    elif modo == "recusa_logo":
        sair("channel 0: open failed: administratively prohibited", 255)
    else:
        servir(porta, modo)

if tty:
    if cenario.get("terminal") == "abre":
        print("CBOKFIM"); sys.exit(0)
    sair("This account is currently not available.", 1, sys.stdout)
if comando:
    if cenario.get("comando") == "roda":
        print("CBOKFIM"); sys.exit(0)
    sair("This account is currently not available.", 1, sys.stdout)
'''

FAKE_SFTP = '''
import json, os, sys

cenario = json.loads(os.environ.get("CB_FAKE", "{}"))
argv = sys.argv[1:]
with open(os.environ["CB_FAKE_LOG"], "a") as log:
    log.write(json.dumps(["sftp"] + argv) + "\\n")
sys.stdin.read()
alvo = argv[-1]
usuario, _, host = alvo.partition("@")
if cenario.get("rede"):
    sys.stderr.write("ssh: connect to host %s port 22: Operation timed out\\n" % host)
    sys.exit(255)
if cenario.get("exige_chave") and "PubkeyAuthentication=no" in argv:
    sys.stderr.write("%s@%s: Permission denied (publickey).\\n" % (usuario, host))
    sys.exit(255)
if cenario.get("sftp") == "recusa":
    sys.stderr.write("subsystem request failed on channel 0\\n")
    sys.exit(1)
print("sftp> pwd")
print("Remote working directory: /home/%s" % usuario)
print("sftp> ls -1")
for n in range(cenario.get("itens", 2)):
    print("perfil-%d" % n)
'''

FAKE_TAILSCALE = '''
import os, sys

args = sys.argv[1:]
if args[:1] == ["version"]:
    print("1.80.0")
elif args[:2] == ["status", "--json"]:
    print('{"BackendState": "%s"}' % os.environ.get("CB_FAKE_ESTADO", "Running"))
    sys.exit(0 if os.environ.get("CB_FAKE_ESTADO", "Running") == "Running" else 1)
elif args[:1] == ["status"]:
    print(open(os.environ["CB_FAKE_STATUS"]).read(), end="")
else:
    sys.exit(2)
'''

STATUS_SO_O_SERVIDOR = (
    "100.64.0.10   mac-do-socio  socio@  macOS  -\n"
    "100.64.0.20   servidor-teste  dono@  linux  active; direct\n"
)
STATUS_COM_OUTRO_APARELHO = STATUS_SO_O_SERVIDOR + "100.64.0.30   notebook-do-dono  dono@  windows  offline\n"


def instalar_falsos(pasta: Path, falsos: dict[str, str]) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, codigo in falsos.items():
        alvo = pasta / nome
        alvo.write_text(f"#!{sys.executable}\n{codigo}", encoding="utf-8")
        alvo.chmod(alvo.stat().st_mode | stat.S_IXUSR)
    return pasta


class Ambiente:
    def __init__(self, base: Path, cenario: dict | None = None, status: str = STATUS_SO_O_SERVIDOR):
        self.base = base
        self.casa = base / "casa"
        self.tmp = base / "tmp"
        self.falsos = base / "falsos"
        self.registro = base / "chamadas.log"
        for pasta in (self.casa, self.tmp):
            pasta.mkdir(parents=True, exist_ok=True)
        self.registro.write_text("", encoding="utf-8")
        (base / "status.txt").write_text(status, encoding="utf-8")
        instalar_falsos(
            self.falsos, {"ssh": FAKE_SSH, "sftp": FAKE_SFTP, "tailscale": FAKE_TAILSCALE}
        )
        self.env = {
            "PATH": f"{self.falsos}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.casa),
            "TMPDIR": str(self.tmp),
            "CB_ESPERA": "1",
            "CB_FAKE": json.dumps(cenario or {}),
            "CB_FAKE_LOG": str(self.registro),
            "CB_FAKE_CONTA": CONTA,
            "CB_FAKE_STATUS": str(base / "status.txt"),
        }

    def chamadas(self) -> list[list[str]]:
        linhas = self.registro.read_text(encoding="utf-8").splitlines()
        return [json.loads(linha) for linha in linhas]

    def rodar(self, script: str, *args: str, env: dict | None = None, timeout: int = 120):
        ambiente = {**self.env, **(env or {})}
        return subprocess.run(
            [BASH, str(PASTA_DOS_SCRIPTS / script), *args],
            env=ambiente,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )


def arvore(pasta: Path) -> list[str]:
    return sorted(str(item.relative_to(pasta)) for item in pasta.rglob("*"))
