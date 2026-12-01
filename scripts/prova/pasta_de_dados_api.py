import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
BASE_DIR = Path(sys.argv[2]).resolve()
PORT = int(sys.argv[3])
URL = f"http://127.0.0.1:{PORT}"

CASA = BASE_DIR / "casa"
if sys.platform == "win32":
    HOST = "windows"
    LOCAL = CASA / "AppData" / "Local"
    PADRAO = LOCAL / "CloakBrowser Manager"
else:
    HOST = "macos"
    LOCAL = None
    PADRAO = CASA / "Library" / "Application Support" / "CloakBrowser Manager"
NUVEM = CASA / "Dropbox" / "dados-antigos"
OUTRA = BASE_DIR / "outra" / "Manager"


def ambiente():
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    env["HOME"] = str(CASA)
    env["USERPROFILE"] = str(CASA)
    if LOCAL:
        env["LOCALAPPDATA"] = str(LOCAL)
    env["CLOAKBROWSER_CACHE_DIR"] = str(BASE_DIR / "cache")
    return env


def chamar(metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(
        URL + caminho, data=dados, method=metodo, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def conferir(rotulo, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {rotulo} {extra}\n")
    sys.stdout.flush()
    if not ok:
        conferir.falhou = True


conferir.falhou = False


def subir():
    log = open(BASE_DIR / "servidor.log", "ab")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO,
        env=ambiente(),
        stdout=log,
        stderr=log,
    )
    for _ in range(120):
        try:
            urllib.request.urlopen(URL + "/api/status", timeout=2).read()
            return proc
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    proc.terminate()
    raise SystemExit("o Manager não subiu")


def parar(proc):
    proc.terminate()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


def fotografia(pasta):
    achado = {}
    for raiz, pastas, arquivos in os.walk(pasta):
        for nome in pastas:
            achado[Path(raiz, nome).relative_to(pasta).as_posix() + "/"] = ""
        for nome in arquivos:
            caminho = Path(raiz, nome)
            achado[caminho.relative_to(pasta).as_posix()] = hashlib.sha256(caminho.read_bytes()).hexdigest()
    return {k: v for k, v in achado.items() if k != "logs/" and not k.startswith("logs/") and not k.endswith("-shm")}


def perfis():
    return sorted(p["name"] for p in chamar("GET", "/api/profiles")[1])


NUVEM.mkdir(parents=True)
PADRAO.mkdir(parents=True)
(PADRAO / "pasta-de-dados.json").write_text(json.dumps({"data_dir": str(NUVEM)}), encoding="utf-8")

proc = subir()
try:
    st, pasta = chamar("GET", "/api/data-folder")
    conferir("pasta no Dropbox é vista como proibida", st == 200 and pasta["blocked"] and pasta["reason"] == "dropbox", str(pasta.get("reason")))
    conferir("o Manager usa a pasta da nuvem", Path(pasta["path"]) == NUVEM.resolve() or Path(pasta["path"]) == NUVEM)
    ids = []
    for nome in ("Prova A", "Prova B"):
        st, perfil = chamar("POST", "/api/profiles", {"name": nome})
        conferir(f"perfil {nome} criado", st == 201)
        ids.append(perfil["id"])
    cookies = NUVEM / "profiles" / ids[0] / "Default"
    cookies.mkdir(parents=True, exist_ok=True)
    (cookies / "Cookies").write_bytes(b"cookie de prova" * 100)
    st, corpo = chamar("POST", f"/api/profiles/{ids[0]}/launch")
    conferir("abrir perfil na pasta da nuvem é recusado", st == 400 and "Dropbox" in json.dumps(corpo, ensure_ascii=False), str(corpo))
    conferir("a lista de perfis continua aparecendo", perfis() == ["Prova A", "Prova B"])
    st, corpo = chamar("POST", f"/api/profiles/{ids[0]}/archive")
    conferir("o resto da tela continua respondendo", st == 200)
    st, _ = chamar("POST", f"/api/profiles/{ids[0]}/unarchive")
    antes = fotografia(NUVEM)

    st, feito = chamar("POST", "/api/data-folder/move", {})
    conferir("mover para a pasta padrão deu certo", st == 200 and feito["needs_restart"], str(feito)[:200])
    conferir("o aviso diz que a antiga continua e se apaga à mão", "continua intacta" in feito["message"] and "à mão" in feito["message"])
    conferir("a pasta antiga ficou idêntica", fotografia(NUVEM) == antes)
    copiado = fotografia(PADRAO)
    faltando = [k for k in antes if not k.startswith("profiles.db") and k not in copiado]
    conferir("nada faltou na pasta nova", not faltando, str(faltando[:3]))
    conferir("o arquivo de dentro do perfil foi igual", copiado.get(f"profiles/{ids[0]}/Default/Cookies") == antes.get(f"profiles/{ids[0]}/Default/Cookies"))
finally:
    parar(proc)

proc = subir()
try:
    st, pasta = chamar("GET", "/api/data-folder")
    conferir("depois de reiniciar usa a pasta padrão e não está bloqueada", st == 200 and not pasta["blocked"] and Path(pasta["path"]) == PADRAO, str(pasta["path"]))
    conferir("os dois perfis estão lá, com os mesmos nomes", perfis() == ["Prova A", "Prova B"])
    st, perfil = chamar("GET", f"/api/profiles/{ids[0]}")
    conferir("o perfil aponta para a pasta nova", Path(perfil["user_data_dir"]).resolve() == (PADRAO / "profiles" / ids[0]).resolve(), perfil["user_data_dir"])

    st, feito = chamar("POST", "/api/data-folder/move", {"destination": str(OUTRA)})
    conferir("escolher outra pasta pela tela deu certo", st == 200, str(feito)[:200])
    conferir("a pasta padrão (de onde saiu) ficou idêntica", fotografia(PADRAO).keys() >= {k for k in copiado if k != "pasta-de-dados.json" and not k.startswith("profiles.db")})
    st, recusa = chamar("POST", "/api/data-folder/move", {"destination": str(NUVEM / "novo")})
    conferir("destino em pasta de nuvem é recusado", st == 409, str(recusa))
    st, recusa = chamar("POST", "/api/data-folder/move", {"destination": str(OUTRA)})
    conferir("destino que já tem arquivos é recusado", st == 409, str(recusa))
finally:
    parar(proc)

proc = subir()
try:
    st, pasta = chamar("GET", "/api/data-folder")
    conferir("a pasta escolhida sobrevive ao reinício", st == 200 and Path(pasta["path"]) == OUTRA.resolve() and not pasta["blocked"], str(pasta["path"]))
    conferir("os perfis continuam os mesmos", perfis() == ["Prova A", "Prova B"])
    conferir("a pasta antiga na nuvem segue idêntica", fotografia(NUVEM) == antes)
finally:
    parar(proc)

log = (BASE_DIR / "servidor.log").read_text(encoding="utf-8", errors="replace")
conferir("o log do servidor não tem Traceback", "Traceback" not in log)
sys.stdout.write("FIM tudo certo\n" if not conferir.falhou else "FIM com falha\n")
sys.exit(1 if conferir.falhou else 0)
