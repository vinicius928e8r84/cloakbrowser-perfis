import http.client
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SUBIDA = "--servir"
SENHA_DO_MAC = "senha-do-mac-de-prova"
FORA_DE_UM_SITE = "https://site-qualquer.example"
REBIND = "rebind.example"
RECUSA = "Pedido de fora do Manager recusado"
JANELA = (
    "Mac: a janela do app (WKWebView) num Mac de verdade, criando perfil, abrindo perfil e salvando Configurações "
    "(aqui o runtime nativo de macOS é simulado no Linux e a janela é um Chromium headless)"
)


def no_lote():
    return os.environ.get("LOTE_PRS", "157,159").split(",")


def conferir(pr, rotulo, ok, extra=""):
    marca = f"[#{pr}] " if pr else ""
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {marca}{rotulo} {extra}".rstrip() + "\n")
    sys.stdout.flush()
    conferir.falhou = conferir.falhou or not ok


conferir.falhou = False


def servir():
    from backend import runtime

    runtime.detect_host_os = lambda platform_name=None: "macos"
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import entrada_api

    entrada_api.servir()


def porta_livre():
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        return soquete.getsockname()[1]


def pedir(porta, metodo, caminho, corpo=None, host=None, origem=None):
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=120)
    cabecalhos = {"Host": host or f"127.0.0.1:{porta}"}
    if origem:
        cabecalhos["Origin"] = origem
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        cabecalhos["Content-Type"] = "application/json"
    conexao.request(metodo, caminho, body=dados, headers=cabecalhos)
    resposta = conexao.getresponse()
    texto = resposta.read().decode(errors="replace")
    conexao.close()
    try:
        return resposta.status, json.loads(texto or "null")
    except ValueError:
        return resposta.status, texto


def recusado(resposta):
    st, corpo = resposta
    return st == 403 and isinstance(corpo, dict) and corpo.get("detail") == RECUSA


def subir(arvore, base, porta):
    casa = base / "casa"
    casa.mkdir(parents=True)
    (base / "servidor").mkdir()
    (base / "disco.txt").write_text("40")
    variaveis = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    variaveis.update(
        HOME=str(casa),
        LIC_OFF="1",
        CLOAKBROWSER_MANAGER_DATA_DIR=str(base / "dados do Mac"),
        CLOAKBROWSER_CACHE_DIR=str(base / "cache"),
        PROVA_SERVIDOR=str(base / "servidor"),
        PROVA_CHAVEIRO=str(base / "chaveiro.txt"),
        PROVA_DISCO=str(base / "disco.txt"),
        PROVA_PORTA=str(porta),
        PYTHONPATH=str(arvore),
    )
    if os.environ.get("PROVA_RESTIC"):
        variaveis["CLOAKBROWSER_MANAGER_RESTIC"] = os.environ["PROVA_RESTIC"]
    log = open(base / "log-manager.txt", "ab")
    processo = subprocess.Popen([sys.executable, __file__, SUBIDA], cwd=arvore, env=variaveis, stdout=log, stderr=log)
    for _ in range(240):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/status", timeout=2).read()
            return processo
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    processo.terminate()
    raise SystemExit("o Manager não subiu")


def upgrade(porta, host):
    with socket.create_connection(("127.0.0.1", porta), timeout=30) as soquete:
        pedido = (
            f"GET /api/profiles/x/cdp HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        soquete.sendall(pedido.encode())
        return soquete.recv(200).decode(errors="replace").split("\r\n")[0]


def trecho_159_api(porta, base):
    pr = 159
    local = f"127.0.0.1:{porta}"
    manager = f"http://{local}"
    conferir(pr, "GET /api/settings pelo 127.0.0.1, sem Origin: 200", pedir(porta, "GET", "/api/settings")[0] == 200)
    for caminho in ("/api/settings", "/api/entrada/folha", "/api/profiles", "/"):
        resposta = pedir(porta, "GET", caminho, host=f"{REBIND}:{porta}")
        conferir(pr, f"Host {REBIND}:{porta} em GET {caminho}: 403 do Manager", recusado(resposta), str(resposta[0]))
    for host in ("127.0.0.1.nip.io", f"localhost:{porta}@{REBIND}", f"192.0.2.10:{porta}", "[::1"):
        resposta = pedir(porta, "GET", "/api/settings", host=host)
        conferir(pr, f"Host parecido com o local ({host}): 403", recusado(resposta), str(resposta[0]))
    for host in (f"localhost:{porta}", f"[::1]:{porta}", "127.0.0.1:18081", "localhost:5173"):
        st = pedir(porta, "GET", "/api/settings", host=host)[0]
        conferir(pr, f"Host local {host} (porta qualquer, túnel e Vite): 200", st == 200, str(st))
    resposta = pedir(porta, "POST", "/api/entrada/adiar", origem=FORA_DE_UM_SITE)
    estado = pedir(porta, "GET", "/api/entrada")[1].get("estado")
    conferir(pr, "POST /api/entrada/adiar com Origin de outro site: 403 e o estado não muda", recusado(resposta) and estado is None, str(estado))
    st, adiada = pedir(porta, "POST", "/api/entrada/adiar", origem=manager)
    conferir(pr, "POST /api/entrada/adiar com a Origin do Manager: 200 e adiada", st == 200 and adiada.get("estado") == "adiada", str(st))
    st, perfil = pedir(porta, "POST", "/api/profiles", {"name": "Perfil da janela"}, origem=manager)
    conferir(pr, "POST /api/profiles com a Origin do Manager: 201", st == 201, str(st))
    resposta = pedir(porta, "POST", "/api/profiles", {"name": "Perfil de outro site"}, origem=FORA_DE_UM_SITE)
    nomes = [p["name"] for p in pedir(porta, "GET", "/api/profiles")[1]]
    conferir(pr, "POST /api/profiles de outro site: 403 e o perfil não é criado", recusado(resposta) and "Perfil de outro site" not in nomes, str(nomes))
    for metodo, corpo in (("PUT", {"notes": "de fora"}), ("PATCH", {"notes": "de fora"}), ("DELETE", None)):
        resposta = pedir(porta, metodo, f"/api/profiles/{perfil.get('id')}", corpo, origem=FORA_DE_UM_SITE)
        conferir(pr, f"{metodo} no perfil vindo de outro site: 403", recusado(resposta), str(resposta[0]))
    _, depois = pedir(porta, "GET", f"/api/profiles/{perfil.get('id')}")
    conferir(pr, "o perfil segue lá, sem a nota de fora", isinstance(depois, dict) and depois.get("notes") != "de fora")
    st = pedir(porta, "PUT", "/api/settings", {"mac_name": "Mac de prova do lote"}, origem=manager)[0]
    conferir(pr, "PUT /api/settings (nome do Mac) com a Origin do Manager: 200", st == 200, str(st))
    linha = upgrade(porta, f"{REBIND}:{porta}")
    conferir(pr, f"WebSocket em /api/profiles/x/cdp com Host {REBIND}: recusado no upgrade", " 403" in linha, linha)
    log = (base / "log-manager.txt").read_text(errors="replace")
    conferir(pr, "o log registra a recusa do WebSocket", f"Pedido recusado: host={REBIND}:{porta}" in log)
    return perfil


def entrar(porta):
    ok = pedir(porta, "PUT", "/api/servidor", {"endereco": "servidor-de-prova", "conta": "arquivos"})[0] == 200
    ok = ok and pedir(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200
    st, papel = pedir(porta, "POST", "/api/entrada/senha")
    return ok and st == 200 and papel == {"papel": "primeiro"}


def trecho_157(porta, base):
    pr = 157
    conferir(pr, "liga o compartilhamento e cria a senha do restic (primeiro Mac)", entrar(porta))
    senha = (base / "chaveiro.txt").read_text()
    st, folha = pedir(porta, "GET", "/api/entrada/folha")
    conferir(pr, "antes de concluir, GET /api/entrada/folha segue 200 com a senha", st == 200 and folha.get("senha_do_restic") == senha, str(st))
    st, adiada = pedir(porta, "POST", "/api/entrada/adiar")
    conferir(pr, "antes de concluir, adiar segue 200 e grava adiada", st == 200 and adiada.get("estado") == "adiada", str(st))
    st, pronto = pedir(porta, "POST", "/api/entrada/concluir")
    conferir(pr, "POST /api/entrada/concluir: 200 e concluida", st == 200 and pronto.get("estado") == "concluida", str(st))
    st, folha = pedir(porta, "GET", "/api/entrada/folha")
    sem_senha = senha not in json.dumps(folha)
    conferir(pr, "depois de concluir, GET /api/entrada/folha: 409 sem a senha no corpo", st == 409 and sem_senha, str(folha)[:120])
    conferir(pr, "a recusa manda imprimir em Configurações › Compartilhamento", "Configurações" in str(folha))
    st, recusa = pedir(porta, "POST", "/api/entrada/adiar")
    estado = pedir(porta, "GET", "/api/entrada")[1].get("estado")
    conferir(pr, "POST /api/entrada/adiar depois de concluir: 409 e o estado segue concluida", st == 409 and estado == "concluida", f"{st} {estado} {recusa}")
    st, folha = pedir(porta, "GET", "/api/entrada/folha")
    conferir(pr, "a folha segue 409 depois da tentativa de adiar", st == 409 and senha not in json.dumps(folha), str(st))
    st, errada = pedir(porta, "POST", "/api/compartilhamento/folha", {"senha_do_mac": "errada"})
    conferir(pr, "Configurações com a senha do Mac errada: 403 sem a senha", st == 403 and senha not in json.dumps(errada), str(st))
    st, certa = pedir(porta, "POST", "/api/compartilhamento/folha", {"senha_do_mac": SENHA_DO_MAC})
    conferir(pr, "Configurações com a senha do Mac certa: 200 com a senha", st == 200 and certa.get("senha_do_restic") == senha, str(st))
    return senha


def juntas_api(porta, senha):
    manager = f"http://127.0.0.1:{porta}"
    resposta = pedir(porta, "GET", "/api/entrada/folha", host=f"{REBIND}:{porta}")
    ok = recusado(resposta) and senha not in json.dumps(resposta[1])
    conferir(None, "juntas: a folha pelo Host de rebinding dá 403 do middleware, antes da rota", ok, str(resposta[0]))
    resposta = pedir(porta, "POST", "/api/entrada/adiar", origem=FORA_DE_UM_SITE)
    estado = pedir(porta, "GET", "/api/entrada")[1].get("estado")
    conferir(None, "juntas: adiar de outro site depois de concluir dá 403 e o estado segue concluida", recusado(resposta) and estado == "concluida")
    st, corpo = pedir(porta, "POST", "/api/entrada/adiar", origem=manager)
    conferir(None, "juntas: adiar com a Origin do Manager passa o middleware e para no 409 da entrada", st == 409 and corpo.get("detail") != RECUSA, str(corpo))
    resposta = pedir(porta, "POST", "/api/compartilhamento/folha", {"senha_do_mac": SENHA_DO_MAC}, origem=FORA_DE_UM_SITE)
    conferir(None, "juntas: a folha de Configurações pedida por outro site, mesmo com a senha certa, dá 403", recusado(resposta))
    st, corpo = pedir(porta, "POST", "/api/compartilhamento/folha", {"senha_do_mac": SENHA_DO_MAC}, origem=manager)
    conferir(None, "juntas: a folha de Configurações com a Origin do Manager e a senha certa sai", st == 200 and corpo.get("senha_do_restic") == senha)


def buscar(pagina, metodo, caminho, corpo=None):
    script = """async ([metodo, caminho, corpo]) => {
        const opcoes = {method: metodo, headers: {"Content-Type": "application/json"}};
        if (corpo !== null) opcoes.body = JSON.stringify(corpo);
        try {
            const r = await fetch(caminho, opcoes);
            return [r.status, await r.text()];
        } catch (erro) { return [0, String(erro)]; }
    }"""
    return pagina.evaluate(script, [metodo, caminho, corpo])


def navegador(porta, prs, senha):
    from playwright.sync_api import sync_playwright

    regra = f"--host-resolver-rules=MAP {REBIND} 127.0.0.1"
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch(channel="chromium-headless-shell", args=["--no-sandbox", regra])
        try:
            pagina = chromium.new_page()
            pagina.goto(f"http://127.0.0.1:{porta}/api/status")
            if "159" in prs:
                with pagina.expect_request(lambda pedido: pedido.method == "POST") as enviado:
                    st, _ = buscar(pagina, "POST", "/api/profiles", {"name": "Perfil do Chromium"})
                origem = enviado.value.all_headers().get("origin")
                ok = st == 201 and origem == f"http://127.0.0.1:{porta}"
                conferir(159, "Chromium na origem do Manager: POST /api/profiles com Origin dá 201", ok, f"{st} {origem}")
                st, _ = buscar(pagina, "PUT", "/api/settings", {"mac_name": "Mac do Chromium"})
                nome = pedir(porta, "GET", "/api/settings")[1].get("mac_name")
                conferir(159, "Chromium na origem do Manager: PUT /api/settings dá 200 e grava o nome", st == 200 and nome == "Mac do Chromium", str(nome))
            if "157" in prs:
                st, corpo = buscar(pagina, "GET", "/api/entrada/folha")
                conferir(157, "Chromium na origem do Manager: a folha do assistente dá 409 sem a senha", st == 409 and senha not in corpo, str(st))
                st, corpo = buscar(pagina, "POST", "/api/entrada/adiar")
                conferir(157, "Chromium na origem do Manager: adiar depois de concluir dá 409", st == 409, str(st))
                st, corpo = buscar(pagina, "POST", "/api/compartilhamento/folha", {"senha_do_mac": SENHA_DO_MAC})
                conferir(157, "Chromium na origem do Manager: a folha de Configurações com a senha do Mac sai", st == 200 and senha in corpo, str(st))
            if "159" in prs:
                for caminho in ("/", "/api/settings", "/api/entrada/folha"):
                    resposta = pagina.goto(f"http://{REBIND}:{porta}{caminho}")
                    texto = resposta.text()
                    ok = resposta.status == 403 and RECUSA in texto and senha not in texto
                    conferir(159, f"Chromium com DNS rebinding ({REBIND}) em {caminho}: 403", ok, str(resposta.status))
                st, corpo = buscar(pagina, "GET", "/api/entrada/folha")
                ok = st == 403 and senha not in corpo
                conferir(159, "um script na página de rebinding lendo a folha: 403 sem a senha", ok, str(st))
        finally:
            chromium.close()


def prova(arvore, base):
    base.mkdir(parents=True)
    prs = no_lote()
    porta = porta_livre()
    processo = subir(arvore, base, porta)
    (base / "pid.txt").write_text(str(processo.pid))
    senha = None
    try:
        status = pedir(porta, "GET", "/api/status")[1]
        conferir(None, "o Manager subiu com o runtime nativo de macOS simulado", status.get("runtime_mode") == "native", str(status.get("runtime_mode")))
        if "159" in prs:
            trecho_159_api(porta, base)
        if "157" in prs:
            senha = trecho_157(porta, base)
        if "157" in prs and "159" in prs and senha:
            juntas_api(porta, senha)
        navegador(porta, prs, senha or "senha-que-nao-existe")
    finally:
        processo.terminate()
        processo.wait(timeout=30)
    conferir(None, "o Manager de teste parou", processo.poll() is not None)
    if "159" in prs:
        sys.stdout.write(f"FORA   [#159] {JANELA}\n")
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
