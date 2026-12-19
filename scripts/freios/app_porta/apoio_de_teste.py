import base64
import json
import re
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from scripts.freios.app_porta.api import ClienteApp
from scripts.freios.app_porta.configuracao import Configuracao

REPO = "dono/repo"
APP_ID = 424242
INSTALACAO = 777
HEAD = "a" * 40
OUTRO = "b" * 40
ID_DO_ACTIONS = 15368


PASTA_DAS_CHAVES = tempfile.TemporaryDirectory()
CACHE_DE_CHAVES = {}


def chave_de_teste(nome="padrao"):
    if nome not in CACHE_DE_CHAVES:
        pasta = Path(PASTA_DAS_CHAVES.name) / nome
        pasta.mkdir()
        CACHE_DE_CHAVES[nome] = gerar_chave(pasta)
    return CACHE_DE_CHAVES[nome]


def gerar_chave(pasta):
    chave = Path(pasta) / "chave.pem"
    subprocess.run(["openssl", "genrsa", "-out", str(chave), "2048"], capture_output=True, check=True)
    chave.chmod(0o600)
    publica = Path(pasta) / "publica.pem"
    subprocess.run(["openssl", "rsa", "-in", str(chave), "-pubout", "-out", str(publica)], capture_output=True, check=True)
    return chave, publica


def sem_base64(texto):
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def jwt_confere(token, publica, agora):
    cabecalho, corpo, assinatura = token.split(".")
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "assinatura"
        arquivo.write_bytes(sem_base64(assinatura))
        feito = subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", str(publica), "-signature", str(arquivo)],
            input=f"{cabecalho}.{corpo}".encode("ascii"), capture_output=True, check=False,
        )
    dados = json.loads(sem_base64(corpo))
    return feito.returncode == 0 and dados["exp"] > agora and dados["exp"] - dados["iat"] <= 600 and dados["iss"] == str(APP_ID)


def pr_de(numero, head=HEAD, **campos):
    pr = {
        "number": numero,
        "state": "open",
        "updated_at": "2026-12-14T10:00:00Z",
        "head": {"sha": head, "ref": f"pi/tarefa-{numero}"},
        "base": {"ref": "main"},
        "user": {"login": "Kyph3rzer0"},
        "author_association": "COLLABORATOR",
        "body": "",
    }
    pr.update(campos)
    return pr


def configuracao_de(pasta, chave, url, **extras):
    return Configuracao(app_id=str(APP_ID), repositorio=REPO, chave=chave, trabalho=Path(pasta) / "trabalho", api_url=url, **extras)


class Respostas(BaseHTTPRequestHandler):
    def log_message(self, *_):
        return None

    def enviar(self, status, corpo=None):
        dados = json.dumps(corpo if corpo is not None else {}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def quem_chama(self):
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if token in self.server.tokens:
            return "instalacao", self.server.tokens[token]
        if token.count(".") == 2 and jwt_confere(token, self.server.publica, self.server.agora()):
            return "app", None
        return None, None

    def pagina(self, itens, consulta):
        pagina = int(consulta.get("page", ["1"])[0])
        por_pagina = int(consulta.get("per_page", ["100"])[0])
        return itens[(pagina - 1) * por_pagina : pagina * por_pagina]

    def lido(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(tamanho)) if tamanho else {}

    def do_GET(self):
        self.tratar("GET")

    def do_POST(self):
        self.tratar("POST")

    def do_PATCH(self):
        self.tratar("PATCH")

    def tratar(self, metodo):
        url = urlparse(self.path)
        consulta = parse_qs(url.query)
        corpo = self.lido() if metodo != "GET" else None
        quem, permissoes = self.quem_chama()
        self.server.pedidos.append((metodo, url.path, corpo, quem, permissoes))
        if quem is None:
            return self.enviar(401, {"message": "Bad credentials"})
        for padrao, funcao in self.server.rotas:
            achado = re.fullmatch(padrao, url.path)
            if achado and funcao[0] == metodo:
                return funcao[1](self, achado, consulta, corpo, quem, permissoes)
        return self.enviar(404, {"message": "Not Found"})


def exige(permissoes, nome, nivel):
    ordem = {"read": 1, "write": 2}
    return ordem.get((permissoes or {}).get(nome), 0) >= ordem[nivel]


class GitHubDeMentira(ThreadingHTTPServer):
    def __init__(self, publica):
        super().__init__(("127.0.0.1", 0), Respostas)
        self.publica = publica
        self.agora = lambda: datetime.now(timezone.utc).timestamp()
        self.tokens = {}
        self.pedidos = []
        self.prs = {}
        self.comentarios = {}
        self.corridas = []
        self.contador = 0
        self.permissoes_do_app = {"checks": "write", "actions": "read", "pull_requests": "read", "contents": "read", "metadata": "read"}
        self.eventos = []
        self.selecao = "selected"
        self.recusar_head = set()
        self.validade = timedelta(hours=1)
        self.rotas = [
            (r"/app", ("GET", rota_app)),
            (rf"/repos/{REPO}/installation", ("GET", rota_instalacao)),
            (rf"/app/installations/{INSTALACAO}/access_tokens", ("POST", rota_token)),
            (rf"/repos/{REPO}/pulls", ("GET", rota_prs)),
            (rf"/repos/{REPO}/pulls/(\d+)", ("GET", rota_pr)),
            (rf"/repos/{REPO}/pulls/(\d+)/(reviews|files)", ("GET", rota_vazia)),
            (rf"/repos/{REPO}/issues/(\d+)/comments", ("GET", rota_comentarios)),
            (rf"/repos/{REPO}/compare/.+", ("GET", rota_comparacao)),
            (rf"/repos/{REPO}/pulls/(\d+)/commits", ("GET", rota_commits_da_pr)),
            (rf"/repos/{REPO}/contents/.+", ("GET", rota_arquivo)),
            (rf"/repos/{REPO}/actions/runs", ("GET", rota_rodadas)),
            (rf"/repos/{REPO}/commits/([^/]+)/check-runs", ("GET", rota_corridas)),
            (rf"/repos/{REPO}/check-runs", ("POST", rota_criar)),
            (rf"/repos/{REPO}/check-runs/(\d+)", ("PATCH", rota_atualizar)),
        ]
        threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"

    def chamadas(self, metodo, prefixo):
        return [p for p in self.pedidos if p[0] == metodo and p[1].startswith(prefixo)]

    def corrida(self, nome, sha, app=APP_ID, **campos):
        self.contador += 1
        run = {"id": 1000 + self.contador, "name": nome, "head_sha": sha, "app": {"id": app}, "status": "completed",
               "conclusion": "success", "external_id": "", "output": {"title": "", "summary": ""}}
        run.update(campos)
        self.corridas.append(run)
        return run


def rota_app(h, achado, consulta, corpo, quem, permissoes):
    if quem != "app":
        return h.enviar(401)
    h.enviar(200, {"id": APP_ID, "slug": "porta-de-mentira", "permissions": h.server.permissoes_do_app, "events": h.server.eventos})


def rota_instalacao(h, achado, consulta, corpo, quem, permissoes):
    h.enviar(200, {"id": INSTALACAO, "repository_selection": h.server.selecao})


def rota_token(h, achado, consulta, corpo, quem, permissoes):
    servidor = h.server
    servidor.contador += 1
    token = f"ghs_de_mentira_{servidor.contador}"
    servidor.tokens[token] = dict(corpo["permissions"])
    expira = (datetime.now(timezone.utc) + servidor.validade).strftime("%Y-%m-%dT%H:%M:%SZ")
    h.enviar(201, {"token": token, "expires_at": expira, "permissions": corpo["permissions"]})


def rota_prs(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "pull_requests", "read"):
        return h.enviar(403)
    abertas = [pr for pr in h.server.prs.values() if pr["state"] == "open"]
    h.enviar(200, h.pagina(abertas, consulta))


def rota_pr(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "pull_requests", "read"):
        return h.enviar(403)
    pr = h.server.prs.get(int(achado.group(1)))
    h.enviar(200 if pr else 404, pr)


def rota_vazia(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "pull_requests", "read"):
        return h.enviar(403)
    if achado.group(2) == "reviews":
        return h.enviar(200, h.server.comentarios.get(("reviews", int(achado.group(1))), []))
    h.enviar(200, h.server.comentarios.get(("files", int(achado.group(1))), []))


def rota_comparacao(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "contents", "read"):
        return h.enviar(403)
    h.enviar(200, {"merge_base_commit": {"sha": "e" * 40}})


def rota_commits_da_pr(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "pull_requests", "read"):
        return h.enviar(403)
    pr = h.server.prs.get(int(achado.group(1)))
    h.enviar(200 if pr else 404, [{"sha": pr["head"]["sha"]}] if pr else None)


def rota_rodadas(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "actions", "read"):
        return h.enviar(403)
    h.enviar(200, {"workflow_runs": []})


def rota_arquivo(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "contents", "read"):
        return h.enviar(403)
    h.enviar(404, {"message": "Not Found"})


def rota_comentarios(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "pull_requests", "read"):
        return h.enviar(403)
    h.enviar(200, h.server.comentarios.get(("comments", int(achado.group(1))), []))


def rota_corridas(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "checks", "read"):
        return h.enviar(403)
    do_commit = [run for run in h.server.corridas if run["head_sha"] == achado.group(1)]
    h.enviar(200, {"total_count": len(do_commit), "check_runs": h.pagina(do_commit, consulta)})


def rota_criar(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "checks", "write"):
        return h.enviar(403)
    if corpo["head_sha"] in h.server.recusar_head:
        return h.enviar(422, {"message": "Validation Failed"})
    run = h.server.corrida(corpo["name"], corpo["head_sha"], status=corpo["status"], conclusion=corpo.get("conclusion"),
                           external_id=corpo.get("external_id", ""), output=corpo.get("output", {}))
    h.enviar(201, run)


def rota_atualizar(h, achado, consulta, corpo, quem, permissoes):
    if not exige(permissoes, "checks", "write"):
        return h.enviar(403)
    run = next((r for r in h.server.corridas if r["id"] == int(achado.group(1))), None)
    if run is None or run["app"]["id"] != APP_ID:
        return h.enviar(404)
    if run["head_sha"] in h.server.recusar_head:
        return h.enviar(422, {"message": "Validation Failed"})
    campos = ("status", "conclusion", "external_id", "output")
    if run["status"] == "completed":
        campos = ("external_id", "output")
    run.update({chave: valor for chave, valor in corpo.items() if chave in campos})
    h.enviar(200, run)


class ComOServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()
        cls.chave, cls.publica = chave_de_teste()

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    def setUp(self):
        self.servidor = GitHubDeMentira(self.publica)
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)
        self.config = configuracao_de(self.pasta.name, self.chave, self.servidor.url)
        self.cliente = ClienteApp(self.config)
