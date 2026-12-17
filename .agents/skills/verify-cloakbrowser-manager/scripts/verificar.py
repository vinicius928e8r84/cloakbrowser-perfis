#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[3]
RAIZ = Path(os.environ.get("CB_VERIFICAR_RAIZ") or Path(tempfile.gettempdir()) / "cb-verificar")
CACHE_DO_MOTOR_DE_TESTE = RAIZ / "cache do motor de teste"
NOME_DOS_DADOS = "dados do Manager"
ID_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,40}$")
JORNADAS = ["abrir-app", "criar-perfil", "abrir-perfil", "configuracoes", "shopify-2fa", "processos-web", "expiracao-usuario", "sair"]
CHAVE_PADRAO = Path.home() / ".cloakbrowser" / "license.key"
ESPERA_DO_SHUTDOWN = 30


def escrever(texto):
    sys.stdout.write(texto + "\n")
    sys.stdout.flush()


def pasta_da_corrida(corrida):
    if not ID_VALIDO.match(corrida):
        raise SystemExit(f"run-id '{corrida}' recusado: use letras, números, . _ - (até 41)")
    return RAIZ / corrida


def chromium_do_playwright():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        return Path(p.chromium.executable_path)


def chave_da_licenca():
    if os.environ.get("CLOAKBROWSER_LICENSE_KEY", "").strip():
        return os.environ["CLOAKBROWSER_LICENSE_KEY"].strip()
    if CHAVE_PADRAO.is_file():
        return CHAVE_PADRAO.read_text(encoding="utf-8").strip() or None
    return None


def commit():
    try:
        cabeca = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=False)
        sujo = subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True, check=False)
    except OSError:
        return "desconhecido"
    if cabeca.returncode != 0:
        return "desconhecido (pasta sem git)"
    return cabeca.stdout.strip() + (" (com mudanças fora do commit)" if sujo.stdout.strip() else "")


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pedir(porta, metodo, caminho, corpo=None, tempo=5):
    dados = None if corpo is None else json.dumps(corpo).encode()
    pedido = urllib.request.Request(f"http://127.0.0.1:{porta}{caminho}", data=dados, method=metodo)
    if dados is not None:
        pedido.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(pedido, timeout=tempo) as resposta:
            texto = resposta.read().decode("utf-8", "replace")
            return resposta.status, (json.loads(texto) if texto[:1] in "[{" else texto)
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError):
        return None, None


def vivo(pid):
    if sys.platform == "win32":
        saida = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False)
        return str(pid) in saida.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        estado = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False)
    except OSError:
        return True
    return not estado.stdout.strip().startswith("Z")


def processos_com(trecho):
    if sys.platform == "win32":
        comando = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*' + $env:CB_TRECHO + '*' } "
            "| ForEach-Object { $_.ProcessId }"
        )
        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command", comando],
            capture_output=True, text=True, check=False, env={**os.environ, "CB_TRECHO": trecho},
        )
        return [int(x) for x in saida.stdout.split() if x.isdigit() and int(x) != os.getpid()]
    saida = subprocess.run(["ps", "-axww", "-o", "pid=,args="], capture_output=True, text=True, check=False)
    achados = []
    for linha in saida.stdout.splitlines():
        pid, _, args = linha.strip().partition(" ")
        if trecho in args and pid.isdigit() and int(pid) != os.getpid():
            achados.append(int(pid))
    return achados


def linha_de_comando(pid):
    if sys.platform == "win32":
        comando = "(Get-CimInstance Win32_Process -Filter ('ProcessId=' + $env:CB_PID)).CommandLine"
        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command", comando],
            capture_output=True, text=True, check=False, env={**os.environ, "CB_PID": str(pid)},
        )
    else:
        saida = subprocess.run(["ps", "-ww", "-o", "args=", "-p", str(pid)], capture_output=True, text=True, check=False)
    linha = saida.stdout.strip()
    return linha if saida.returncode == 0 and linha else None


def e_o_manager(pid, dados):
    if not vivo(pid):
        return False
    try:
        linha = linha_de_comando(pid)
    except OSError:
        return None
    if linha is None:
        return None
    partes = [str(dados), Path(__file__).name]
    if sys.platform == "win32":
        linha, partes = linha.lower(), [parte.lower() for parte in partes]
    return re.search(r"\bservir\b", linha) is not None and all(parte in linha for parte in partes)


def ambiente_do_manager(pasta, porta, motor):
    de_fora = ("CLOAKBROWSER_", "CB_FAKE")
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(de_fora) and k != "AUTH_TOKEN"}
    ambiente.update(
        CLOAKBROWSER_MANAGER_DATA_DIR=str(pasta / NOME_DOS_DADOS),
        CB_VERIFICAR_PORTA=str(porta),
        CB_VERIFICAR_CHAVEIRO=str(pasta / "chaveiro.json"),
        HOME=str(pasta / "casa"),
        USERPROFILE=str(pasta / "casa"),
        PYTHONPATH=str(REPO),
        PYTHONUTF8="1",
    )
    if motor == "teste":
        ambiente.update(
            CLOAKBROWSER_BINARY_PATH=str(chromium_do_playwright()),
            CLOAKBROWSER_CACHE_DIR=str(CACHE_DO_MOTOR_DE_TESTE),
        )
    else:
        chave = chave_da_licenca()
        if not chave:
            raise SystemExit("motor licenciado pedido, mas não há CLOAKBROWSER_LICENSE_KEY nem ~/.cloakbrowser/license.key")
        ambiente["CLOAKBROWSER_LICENSE_KEY"] = chave
        ambiente["CLOAKBROWSER_CACHE_DIR"] = str(Path.home() / ".cloakbrowser")
    return ambiente


def servir():
    sys.path.insert(0, str(REPO))
    from backend import runtime

    if sys.platform.startswith("linux"):
        runtime.detect_host_os = lambda *a, **k: "macos"
    from backend import chaveiro

    arquivo = Path(os.environ["CB_VERIFICAR_CHAVEIRO"])

    def ler(servico, conta, _o_que):
        guardado = json.loads(arquivo.read_text()) if arquivo.exists() else {}
        return guardado.get(f"{servico}|{conta}")

    def gravar(servico, conta, segredo, _o_que):
        guardado = json.loads(arquivo.read_text()) if arquivo.exists() else {}
        guardado[f"{servico}|{conta}"] = segredo
        arquivo.write_text(json.dumps(guardado))

    chaveiro.ler_segredo = ler
    chaveiro.gravar_segredo = gravar
    import uvicorn

    from backend.main import app

    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=int(os.environ["CB_VERIFICAR_PORTA"]), log_config=None))
    app.state.uvicorn_server = servidor
    servidor.run()


def subir(corrida, porta, motor):
    pasta = pasta_da_corrida(corrida)
    if pasta.exists():
        raise SystemExit(f"a corrida '{corrida}' já existe em {pasta}: um run-id serve uma vez só; escolha outro")
    porta = porta or porta_livre()
    if pedir(porta, "GET", "/api/health", tempo=1)[0] is not None:
        raise SystemExit(f"a porta {porta} já responde: não é nossa, escolha outra")
    ambiente = ambiente_do_manager(pasta, porta, motor)
    (pasta / NOME_DOS_DADOS).mkdir(parents=True)
    (pasta / "casa").mkdir()
    (pasta / "evidencias").mkdir()
    CACHE_DO_MOTOR_DE_TESTE.mkdir(parents=True, exist_ok=True)
    extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True}
    with open(pasta / "manager.log", "ab") as log:
        processo = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "servir", "--dados", str(pasta / NOME_DOS_DADOS)],
            cwd=REPO, env=ambiente, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **extra,
        )
    instancia = {"pid": processo.pid, "porta": porta, "motor": motor, "commit": commit(), "inicio": time.time()}
    (pasta / "instancia.json").write_text(json.dumps(instancia, indent=2))
    limite = time.monotonic() + 120
    while time.monotonic() < limite:
        if processo.poll() is not None:
            raise SystemExit(f"o Manager saiu com {processo.returncode} antes de ficar pronto; veja {pasta / 'manager.log'}")
        status, corpo = pedir(porta, "GET", "/api/status", tempo=2)
        if status == 200 and isinstance(corpo, dict):
            escrever(f"pronto: http://127.0.0.1:{porta} (pid {processo.pid}, motor {motor}, pasta {pasta})")
            return pasta
        time.sleep(0.5)
    raise SystemExit(f"o Manager não respondeu em 120 s; veja {pasta / 'manager.log'} e rode limpar {corrida}")


def ler_instancia(corrida):
    pasta = pasta_da_corrida(corrida)
    arquivo = pasta / "instancia.json"
    if not arquivo.exists():
        raise SystemExit(f"não há corrida '{corrida}' em {RAIZ} (rode subir antes)")
    return pasta, json.loads(arquivo.read_text())


def doctor(corrida, motor):
    falhas = []

    def item(ok, texto, conserto=""):
        escrever(f"{'ok    ' if ok else 'FALHOU'} {texto}" + ("" if ok else f" -> {conserto}"))
        if not ok:
            falhas.append(texto)

    escrever(f"repo   {REPO}")
    escrever(f"commit {commit()}")
    escrever(f"raiz das corridas {RAIZ}")
    item(sys.version_info >= (3, 12), f"Python {sys.version.split()[0]}", "use Python 3.12 (o do CI)")
    try:
        import cloakbrowser
        import fastapi
        import uvicorn

        pedida = re.search(r"cloakbrowser==([\d.]+)", (REPO / "backend" / "requirements.txt").read_text())
        versao = getattr(cloakbrowser, "__version__", "?")
        item(not pedida or versao == pedida.group(1), f"cloakbrowser {versao}, fastapi {fastapi.__version__}, uvicorn {uvicorn.__version__}",
             "pip install -r backend/requirements.txt")
    except ImportError as erro:
        item(False, f"peças do backend ({erro})", "pip install -r backend/requirements.txt")
    try:
        navegador = chromium_do_playwright()
        item(navegador.exists(), f"Chromium do Playwright em {navegador}", "python -m playwright install chromium")
    except Exception as erro:
        item(False, f"Playwright ({type(erro).__name__})", "pip install -r backend/requirements.txt; python -m playwright install chromium")
    indice = REPO / "frontend" / "dist" / "index.html"
    fontes = [p.stat().st_mtime for p in (REPO / "frontend" / "src").rglob("*") if p.is_file()]
    item(indice.exists(), "frontend/dist/index.html existe", "(cd frontend && npm ci && npm run build)")
    if indice.exists() and fontes and indice.stat().st_mtime < max(fontes):
        escrever("aviso  frontend/dist é mais velho que frontend/src: rode npm run build para dirigir a tela do código atual")
    if sys.platform.startswith("linux"):
        item(bool(os.environ.get("DISPLAY")), f"DISPLAY={os.environ.get('DISPLAY', '')}", "rode sob xvfb-run -n <número fixo> (o perfil abre numa janela)")
    if motor == "licenciado":
        item(chave_da_licenca() is not None, "chave de licença encontrada (não mostrada)", "defina CLOAKBROWSER_LICENSE_KEY ou ~/.cloakbrowser/license.key")
    if corrida:
        pasta, instancia = ler_instancia(corrida)
        porta = instancia["porta"]
        item(vivo(instancia["pid"]), f"processo do Manager {instancia['pid']} vivo", f"rode limpar {corrida} e suba outra corrida")
        status, corpo = pedir(porta, "GET", "/api/status")
        item(status == 200, f"/api/status na porta {porta} -> {status}", "a porta não responde; veja manager.log")
        if isinstance(corpo, dict):
            escrever(f"status {json.dumps({k: corpo.get(k) for k in ('host_os', 'runtime_mode', 'viewer_mode', 'license_tier', 'binary_version', 'profiles_total', 'running_count')})}")
        _, ajustes = pedir(porta, "GET", "/api/settings")
        dados = ajustes.get("data_dir") if isinstance(ajustes, dict) else None
        item(dados is not None and Path(dados).resolve() == (pasta / NOME_DOS_DADOS).resolve(),
             f"a porta é nossa: pasta de dados {dados}", "outro Manager responde nesta porta; não dirija")
    escrever("doctor: vale dirigir" if not falhas else f"doctor: {len(falhas)} problema(s), conserte antes de dirigir")
    return 0 if not falhas else 1


def dirigir(corrida, jornadas):
    pasta, instancia = ler_instancia(corrida)
    sys.path.insert(0, str(AQUI))
    import jornadas as modulo

    return modulo.rodar(pasta, instancia, jornadas, NOME_DOS_DADOS)


def matar(pids):
    for pid in pids:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def limpar(corrida):
    pasta, instancia = ler_instancia(corrida)
    pid, porta = instancia["pid"], instancia["porta"]
    dados = pasta / NOME_DOS_DADOS
    dono = e_o_manager(pid, dados)
    if dono:
        _, ajustes = pedir(porta, "GET", "/api/settings")
        if isinstance(ajustes, dict) and Path(ajustes.get("data_dir", "")).resolve() == dados.resolve():
            pedir(porta, "POST", "/api/shutdown")
        limite = time.monotonic() + ESPERA_DO_SHUTDOWN
        while e_o_manager(pid, dados) and time.monotonic() < limite:
            time.sleep(0.5)
        if e_o_manager(pid, dados):
            matar([pid])
    elif dono is None:
        escrever(f"AVISO: o PID {pid} está vivo e não consegui ler a linha de comando dele; não sei se é o Manager da corrida, então não mato nada por ele")
    elif vivo(pid):
        escrever(f"aviso: o PID {pid} está vivo mas não é o Manager desta corrida (a linha de comando não traz servir e a pasta de dados dela); "
                 "o Manager já tinha saído e o número foi reaproveitado. Não mexo nesse processo")
    sobras = processos_com(str(dados))
    matar(sobras)
    time.sleep(1)
    restantes = [p for p in processos_com(str(dados)) if vivo(p)]
    evidencias = pasta / "evidencias"
    evidencias.mkdir(exist_ok=True)
    if (pasta / "manager.log").exists():
        shutil.copy2(pasta / "manager.log", evidencias / "manager.log")
    for nome in (NOME_DOS_DADOS, "casa", "chaveiro.json"):
        alvo = pasta / nome
        if alvo.is_dir():
            shutil.rmtree(alvo, ignore_errors=True)
        elif alvo.exists():
            alvo.unlink()
    arquivos = [p for p in evidencias.rglob("*") if p.is_file()]
    manager_vivo = e_o_manager(pid, dados) is not False
    situacao = "ainda vivo ou não conferido" if manager_vivo else "parado (o PID hoje é de outro processo)" if vivo(pid) else "parado"
    escrever(f"limpo: Manager {pid} {situacao}, {len(sobras)} processo(s) da pasta de dados encerrados à força, "
             f"{len(restantes)} restante(s), pasta de dados {'apagada' if not dados.exists() else 'AINDA EXISTE'}")
    escrever(f"evidências mantidas: {len(arquivos)} arquivo(s) em {evidencias}")
    return 0 if not restantes and not manager_vivo and not dados.exists() else 1


def provar(corrida, porta, motor, jornadas):
    subir(corrida, porta, motor)
    codigo = 1
    try:
        if doctor(corrida, motor) == 0:
            codigo = dirigir(corrida, jornadas)
    finally:
        codigo = max(codigo, limpar(corrida))
    return codigo


def principal():
    analisador = argparse.ArgumentParser(prog="verificar.py", description="Sobe, examina, dirige e limpa um CloakBrowser Manager de verificação.")
    sub = analisador.add_subparsers(dest="comando", required=True)
    for nome in ("doctor", "subir", "dirigir", "limpar", "provar"):
        p = sub.add_parser(nome)
        p.add_argument("corrida", nargs="?" if nome == "doctor" else None)
        if nome in ("doctor", "subir", "provar"):
            p.add_argument("--motor", choices=["teste", "licenciado"], default="teste")
        if nome in ("subir", "provar"):
            p.add_argument("--porta", type=int, default=0)
        if nome in ("dirigir", "provar"):
            p.add_argument("jornadas", nargs="*", default=None, help=f"padrão: {' '.join(JORNADAS)}")
    sub.add_parser("servir").add_argument("--dados", help="só marca a corrida na linha de comando do Manager")
    sub.add_parser("jornadas")
    sub.add_parser("portal-nuvem")
    args = analisador.parse_args()
    if args.comando == "portal-nuvem":
        from jornada_portal import rodar
        rodar()
        return 0
    if args.comando == "servir":
        servir()
        return 0
    if args.comando == "jornadas":
        escrever("\n".join([*JORNADAS, "modelo-agente", "cloud-api", "permissoes-de-membros", "portal-nuvem", "cartao-de-atualizacao"]))
        return 0
    if args.comando == "doctor":
        return doctor(args.corrida, args.motor)
    if args.comando == "subir":
        subir(args.corrida, args.porta, args.motor)
        return 0
    if args.comando == "dirigir":
        return dirigir(args.corrida, args.jornadas or JORNADAS)
    if args.comando == "limpar":
        return limpar(args.corrida)
    return provar(args.corrida, args.porta, args.motor, args.jornadas or JORNADAS)


if __name__ == "__main__":
    raise SystemExit(principal())
