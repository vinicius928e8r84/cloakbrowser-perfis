import json
import time
import urllib.error
import urllib.request
from datetime import datetime

from scripts.freios.app_porta.assinatura import jwt_do_app
from scripts.freios.app_porta.configuracao import PERMISSOES_DO_APP

POR_PAGINA = 100
MARGEM_DO_TOKEN = 300
PRAZO = 30


class ErroDaApi(Exception):
    def __init__(self, mensagem, status=0):
        super().__init__(mensagem)
        self.status = status


def instante(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).timestamp()


class ClienteApp:
    def __init__(self, config, relogio=time.time, assinar=jwt_do_app):
        self.config = config
        self.relogio = relogio
        self.assinar = assinar
        self.instalacao = None
        self.tokens = {}

    def pedir_bruto(self, metodo, url, credencial, corpo=None):
        dados = None if corpo is None else json.dumps(corpo).encode("utf-8")
        cabecalhos = {
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {credencial}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        pedido = urllib.request.Request(url, data=dados, method=metodo, headers=cabecalhos)
        try:
            with urllib.request.urlopen(pedido, timeout=PRAZO) as resposta:
                texto = resposta.read().decode("utf-8")
        except urllib.error.HTTPError as erro:
            raise ErroDaApi(f"o GitHub respondeu {erro.code} a {metodo} {url}", erro.code) from erro
        except (urllib.error.URLError, TimeoutError, OSError) as erro:
            raise ErroDaApi(f"não consegui falar com o GitHub em {url}: {erro}") from erro
        return json.loads(texto) if texto else None

    def como_app(self, metodo, caminho, corpo=None):
        jwt = self.assinar(self.config.app_id, self.config.chave, self.relogio())
        return self.pedir_bruto(metodo, f"{self.config.api_url}{caminho}", jwt, corpo)

    def id_da_instalacao(self):
        if self.instalacao is None:
            self.instalacao = self.como_app("GET", f"/repos/{self.config.repositorio}/installation")["id"]
        return self.instalacao

    def token(self, permissoes=None):
        permissoes = dict(permissoes or {chave: valor for chave, valor in PERMISSOES_DO_APP.items() if chave != "metadata"})
        chave = json.dumps(permissoes, sort_keys=True)
        guardado = self.tokens.get(chave)
        if guardado and guardado[1] - self.relogio() > MARGEM_DO_TOKEN:
            return guardado[0]
        corpo = {"repositories": [self.config.nome_do_repositorio], "permissions": permissoes}
        resposta = self.como_app("POST", f"/app/installations/{self.id_da_instalacao()}/access_tokens", corpo)
        self.tokens[chave] = (resposta["token"], instante(resposta["expires_at"]))
        return resposta["token"]

    def pedir(self, metodo, caminho, corpo=None, permissoes=None):
        url = f"{self.config.api_url}/repos/{self.config.repositorio}/{caminho}"
        try:
            return self.pedir_bruto(metodo, url, self.token(permissoes), corpo)
        except ErroDaApi as erro:
            if erro.status == 401:
                self.tokens.clear()
            raise

    def todas(self, caminho, permissoes=None):
        itens = []
        pagina = 1
        separador = "&" if "?" in caminho else "?"
        while True:
            lote = self.pedir("GET", f"{caminho}{separador}per_page={POR_PAGINA}&page={pagina}", permissoes=permissoes)
            itens.extend(lote)
            if len(lote) < POR_PAGINA:
                return itens
            pagina += 1
