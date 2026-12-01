import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SUBIDA = "--servir"
SITES = 6


def servir():
    from unittest.mock import AsyncMock, MagicMock

    import uvicorn
    from playwright.async_api import async_playwright

    from backend import (
        aquecimento,
        aquecimento_busca,
        aquecimento_busca_aba,
        aquecimento_sorteio,
        browser_manager,
        listas_comuns,
        main,
    )
    from backend.runtime import RuntimeConfig

    base = Path(os.environ["CLOAKBROWSER_MANAGER_DATA_DIR"])
    falso = int(os.environ["PROVA_FALSO"])
    sistema = "macos" if sys.platform == "darwin" else "linux"
    if sys.platform != "darwin":
        main.browser_mgr.vnc.validate_available = MagicMock()
        main.browser_mgr.vnc.cleanup_stale = AsyncMock()
        main.browser_mgr.cleanup_stale = AsyncMock()
    main.browser_mgr.runtime = RuntimeConfig(sistema, "native", "native-window", base)
    main.browser_mgr._wait_for_cdp = AsyncMock()
    listas = {
        "geral": {
            "sites": [{"texto": f"http://site{n}.localhost:{falso}", "tipo": "notícias"} for n in range(SITES)],
            "buscas": [
                {"texto": "primeira busca", "tipo": "referência", "com_cidade": False},
                {"texto": "segunda busca", "tipo": "referência", "com_cidade": False},
            ],
        }
    }
    listas_comuns.conferir = lambda: {"estado": "ok", "listas": listas}

    async def lancar(**opcoes):
        with open(base / "opcoes.jsonl", "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps({"humanize": opcoes.get("humanize")}) + "\n")
        pw = await async_playwright().start()
        navegador = await pw.chromium.launch(
            headless=True, executable_path=os.environ["PROVA_CHROMIUM"], args=["--no-sandbox"]
        )
        contexto = await navegador.new_context()
        fechar = contexto.close

        async def fechar_tudo(*args, **kwargs):
            await fechar(*args, **kwargs)
            await navegador.close()
            await pw.stop()

        contexto.close = fechar_tudo
        return contexto

    browser_manager.launch_persistent_context_async = lancar
    aquecimento.DURACAO_EM_SEGUNDOS = 30
    aquecimento_sorteio.MENOS_SITES = aquecimento_sorteio.MAIS_SITES = SITES
    aquecimento_busca.MENOS_BUSCAS = aquecimento_busca.MAIS_BUSCAS = int(os.environ["PROVA_BUSCAS"])
    aquecimento_busca.CHANCE_NO_SITE = 0.0
    aquecimento_busca.CHANCE_DE_SEGUIR_LINK_DE_FORA = 1.0
    aquecimento_busca_aba.ENDERECO_DO_GOOGLE = f"http://www.google.localhost:{falso}/"
    uvicorn.run(main.app, host="127.0.0.1", port=int(os.environ["PROVA_PORTA"]))


PAGINA_DO_GOOGLE = "<form action='/search'><input name='q'></form>"
PAGINA_DE_DESAFIO = "<h1>Our systems have detected unusual traffic</h1><form action='/sorry/index'></form>"


def resultados(porta):
    return (
        f"<div id='tads'><a href='http://anuncio.localhost:{porta}/oferta'><h3>Anúncio de cima</h3></a></div>"
        "<div id='rso'>"
        f"<div data-text-ad='1'><a href='http://anuncio2.localhost:{porta}/oferta'><h3>Anúncio no meio</h3></a></div>"
        f"<a rel='sponsored' href='http://anuncio3.localhost:{porta}/oferta'><h3>Patrocinado</h3></a>"
        f"<a href='http://www.google.localhost:{porta}/search?q=relacionada'><h3>Relacionada</h3></a>"
        f"<a href='http://resultado.localhost:{porta}/materia'><h3>Resultado comum</h3></a>"
        "</div>"
    )


def pagina_comum(porta):
    return (
        "<h1>Página de prova</h1>"
        + "".join(f"<p>{n} texto de prova para rolar a página</p>" * 40 for n in range(3))
        + "<a href='/interna-1'>mais</a> <a href='/interna-2'>outra</a>"
        + f"<a href='http://de-fora.localhost:{porta}/pagina'>outro site</a>"
    )


class Falso(ThreadingHTTPServer):
    def __init__(self, porta, modo):
        self.pedidos, self.modo = [], modo
        super().__init__(("127.0.0.1", porta), Pedido)


class Pedido(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def do_GET(self):
        servidor = self.server
        maquina = (self.headers.get("Host") or "").split(":")[0]
        servidor.pedidos.append((maquina, self.path))
        porta = servidor.server_address[1]
        if maquina.startswith("www.google."):
            if self.path.startswith("/search"):
                if servidor.modo == "desafio":
                    self.send_response(302)
                    self.send_header("Location", "/sorry/index?continue=x")
                    self.end_headers()
                    return
                corpo = resultados(porta)
            elif self.path.startswith("/sorry/"):
                corpo = PAGINA_DE_DESAFIO
            else:
                corpo = PAGINA_DO_GOOGLE
        else:
            corpo = pagina_comum(porta)
        dados = f"<html><body>{corpo}</body></html>".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)


def chamar(porta, metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(
        f"http://127.0.0.1:{porta}{caminho}",
        data=dados,
        method=metodo,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=120) as resposta:
            return resposta.status, json.loads(resposta.read() or b"null")
    except urllib.error.HTTPError as erro:
        return erro.code, json.loads(erro.read() or b"null")


def conferir(rotulo, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {rotulo} {extra}\n")
    sys.stdout.flush()
    if not ok:
        conferir.falhou = True


conferir.falhou = False


def subir(repo, base, porta, falso, buscas):
    casa = base / "casa"
    casa.mkdir(parents=True, exist_ok=True)
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    ambiente.update(
        HOME=str(casa),
        USERPROFILE=str(casa),
        CLOAKBROWSER_MANAGER_DATA_DIR=str(base / "dados"),
        CLOAKBROWSER_CACHE_DIR=str(base / "cache"),
        PROVA_PORTA=str(porta),
        PROVA_FALSO=str(falso),
        PROVA_BUSCAS=str(buscas),
        PYTHONPATH=str(repo),
    )
    log = open(base / "log.txt", "ab")
    processo = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), SUBIDA], cwd=repo, env=ambiente, stdout=log, stderr=log
    )
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/status", timeout=2).read()
            return processo
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    processo.terminate()
    raise SystemExit("o Manager não subiu")


def aquecer(porta, perfil):
    st, resposta = chamar(porta, "POST", f"/api/profiles/{perfil}/aquecer")
    if st != 200:
        return None, resposta
    fim = time.monotonic() + 240
    while time.monotonic() < fim:
        _, estado = chamar(porta, "GET", f"/api/profiles/{perfil}/aquecimento")
        if estado["andamento"] is None and estado["ultimo"] is not None:
            return estado, None
        time.sleep(1)
    return None, "o aquecimento não terminou em 240 s"


def cenario(repo, base, porta, falso, modo, buscas):
    base.mkdir(parents=True, exist_ok=True)
    servidor = Falso(falso, modo)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    processo = subir(repo, base, porta, falso, buscas)
    with open(base / "pids.txt", "a", encoding="utf-8") as arquivo:
        arquivo.write(f"{processo.pid}\n")
    try:
        _, perfil = chamar(porta, "POST", "/api/profiles", {"name": f"Prova {modo}", "locale": "pt-BR"})
        estado, erro = aquecer(porta, perfil["id"])
        conferir(f"{modo}: o aquecimento terminou", estado is not None, str(erro or ""))
        if estado is None:
            return
        ultimo = estado["ultimo"]
        pedidos = servidor.pedidos
        pesquisas = [p for m, p in pedidos if m.startswith("www.google.") and p.startswith("/search")]
        anuncios = [m for m, _ in pedidos if m.startswith("anuncio")]
        conferir(f"{modo}: contou como um dia", ultimo["contou"] is True and estado["marca"]["dias"] == 1, ultimo["mensagem"])
        conferir(f"{modo}: nenhum anúncio foi aberto", not anuncios, str(anuncios))
        opcoes = [json.loads(linha) for linha in (base / "dados" / "opcoes.jsonl").read_text().splitlines()]
        conferir(f"{modo}: abriu com o comportamento humano", [o["humanize"] for o in opcoes] == [True])
        _, depois = chamar(porta, "GET", f"/api/profiles/{perfil['id']}")
        conferir(f"{modo}: a opção salva do perfil não mudou", not depois["humanize"])
        if modo == "normal":
            visitados = {m for m, _ in pedidos if m.startswith("site")}
            conferir("normal: uma busca no Google, digitada na caixa", len(pesquisas) == 1 and pesquisas[0].startswith("/search?q="), str(pesquisas))
            conferir("normal: clicou no resultado comum", any(m == "resultado.localhost" for m, _ in pedidos))
            conferir("normal: seguiu um link para outro site", any(m == "de-fora.localhost" for m, _ in pedidos))
            conferir("normal: voltou à lista e visitou os sites", len(visitados) >= 3, str(sorted(visitados)))
            conferir("normal: conta como mais um site", f"{SITES + 1} de {SITES + 1}" in ultimo["mensagem"], ultimo["mensagem"])
            conferir("normal: sem aviso no resumo", "avisos" not in ultimo)
        else:
            conferir("desafio: desistiu e só tentou uma busca no Google", len(pesquisas) == 1, str(pesquisas))
            conferir("desafio: viu o pedido de prova de robô", any(p.startswith("/sorry/") for _, p in pedidos))
            conferir("desafio: não abriu resultado nem link de fora", not any(m in ("resultado.localhost", "de-fora.localhost") for m, _ in pedidos))
            conferir("desafio: anotou no resumo e seguiu com os sites", bool(ultimo.get("avisos")) and "robô" in ultimo["mensagem"], ultimo["mensagem"])
            conferir("desafio: visitou os sites da lista", len({m for m, _ in pedidos if m.startswith("site")}) >= 3)
        st, perfis = chamar(porta, "GET", "/api/profiles")
        conferir(f"{modo}: o perfil continua na lista", st == 200 and any(p["id"] == perfil["id"] for p in perfis))
    finally:
        processo.terminate()
        servidor.shutdown()


def prova(repo, base, porta, falso):
    if not os.environ.get("PROVA_CHROMIUM"):
        sys.stdout.write("PROVA_CHROMIUM não definida: aponte para um Chromium comum (não é o motor do Manager).\n")
        return 2
    cenario(repo, base / "normal", porta, falso, "normal", 1)
    cenario(repo, base / "desafio", porta + 1, falso + 1, "desafio", 2)
    sys.stdout.write("RESULTADO: tudo certo\n" if not conferir.falhou else "RESULTADO: FALHOU\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4])))
