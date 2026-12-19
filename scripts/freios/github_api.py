import base64
import json
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

QUEM_REGISTRA = ("OWNER", "MEMBER", "COLLABORATOR")
POR_PAGINA = 100


class ErroDoGitHub(Exception):
    def __init__(self, mensagem, codigo=None):
        super().__init__(mensagem)
        self.codigo = codigo


class Postado(NamedTuple):
    login: str
    corpo: str
    editado: bool = False


def token_do_gh():
    gh = shutil.which("gh")
    if not gh:
        return ""
    feito = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, check=False)
    return feito.stdout.strip() if feito.returncode == 0 else ""


def token_do_ambiente(env):
    return env.get("GITHUB_TOKEN") or env.get("GH_TOKEN") or token_do_gh()


class Cliente:
    def __init__(self, env):
        self.base = env.get("GITHUB_API_URL") or "https://api.github.com"
        self.repositorio = env["GITHUB_REPOSITORY"]
        self.token = token_do_ambiente(env)

    def cabecalhos(self):
        cabecalhos = {"Accept": "application/vnd.github+json", "Content-Type": "application/json"}
        if self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"
        return cabecalhos

    def pedir(self, metodo, caminho, corpo=None):
        return self.pedir_url(metodo, f"{self.base}/repos/{self.repositorio}/{caminho}", corpo)

    def quem_sou(self):
        return ((self.pedir_url("GET", f"{self.base}/user") or {}).get("login")) or ""

    def pedir_url(self, metodo, url, corpo=None):
        dados = None if corpo is None else json.dumps(corpo).encode("utf-8")
        caminho = url.removeprefix(self.base)
        pedido = urllib.request.Request(url, data=dados, method=metodo, headers=self.cabecalhos())
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                texto = resposta.read().decode("utf-8")
        except urllib.error.HTTPError as erro:
            raise ErroDoGitHub(f"o GitHub respondeu {erro.code} a {caminho}", erro.code) from erro
        except urllib.error.URLError as erro:
            raise ErroDoGitHub(f"não consegui falar com o GitHub em {caminho}: {erro.reason}") from erro
        return json.loads(texto) if texto else None

    def corridas_do_commit(self, sha):
        corridas = []
        pagina = 1
        while True:
            lote = self.pedir("GET", f"commits/{sha}/check-runs?per_page={POR_PAGINA}&page={pagina}")["check_runs"]
            corridas.extend(lote)
            if len(lote) < POR_PAGINA:
                return corridas
            pagina += 1

    def rodadas_da_suite(self, suite):
        dados = self.pedir("GET", f"actions/runs?check_suite_id={int(suite)}&per_page={POR_PAGINA}") or {}
        return [
            {"path": str(rodada.get("path") or "").split("@")[0], "event": rodada.get("event"), "head_sha": rodada.get("head_sha")}
            for rodada in dados.get("workflow_runs") or []
        ]

    def texto_do_arquivo(self, caminho, ref):
        try:
            dados = self.pedir("GET", f"contents/{urllib.parse.quote(caminho)}?ref={ref}")
        except ErroDoGitHub as erro:
            if erro.codigo == 404:
                return None
            raise
        if not isinstance(dados, dict) or dados.get("encoding") != "base64":
            return None
        return base64.b64decode(dados.get("content") or "").decode("utf-8", "replace")

    def todas(self, caminho):
        itens = []
        pagina = 1
        while True:
            lote = self.pedir("GET", f"{caminho}?per_page={POR_PAGINA}&page={pagina}")
            itens.extend(lote)
            if len(lote) < POR_PAGINA:
                return itens
            pagina += 1


def aceitos_em_ordem(registros):
    aceitos = [r for r in registros if r.get("author_association") in QUEM_REGISTRA]
    aceitos.sort(key=lambda r: r.get("submitted_at") or r.get("created_at") or "")
    return aceitos


def corpos_em_ordem(registros):
    return [r.get("body") or "" for r in aceitos_em_ordem(registros)]


def foi_editado(registro):
    criado, mudado = registro.get("created_at"), registro.get("updated_at")
    return bool(criado and mudado and criado != mudado)


def registros_em_ordem(registros):
    return [
        Postado((r.get("user") or {}).get("login") or "", r.get("body") or "", foi_editado(r))
        for r in aceitos_em_ordem(registros)
    ]


def caminhos_dos_arquivos(arquivos):
    caminhos = []
    for arquivo in arquivos:
        caminhos.append(arquivo["filename"])
        if arquivo.get("previous_filename"):
            caminhos.append(arquivo["previous_filename"])
    return caminhos


def caminhos_que_sumiram(arquivos):
    apagados = [arquivo["filename"] for arquivo in arquivos if arquivo.get("status") == "removed"]
    return apagados + [arquivo["previous_filename"] for arquivo in arquivos if arquivo.get("previous_filename")]


def ler_pr(cliente, numero):
    pr = cliente.pedir("GET", f"pulls/{numero}")
    registros = cliente.todas(f"issues/{numero}/comments") + cliente.todas(f"pulls/{numero}/reviews")
    arquivos = cliente.todas(f"pulls/{numero}/files")
    return {
        "corpo": pr.get("body") or "",
        "registros": corpos_em_ordem(registros),
        "postados": registros_em_ordem(registros),
        "head": pr["head"]["sha"],
        "arquivos": caminhos_dos_arquivos(arquivos),
        "apagados": caminhos_que_sumiram(arquivos),
        "autor": (pr.get("user") or {}).get("login"),
        "ramo_base": (pr.get("base") or {}).get("ref"),
    }


def ponto_de_saida_e_commits(cliente, numero, ramo_base, head):
    comparacao = cliente.pedir("GET", f"compare/{urllib.parse.quote(ramo_base or '', safe='')}...{head}")
    saida = ((comparacao or {}).get("merge_base_commit") or {}).get("sha")
    if not saida:
        raise ErroDoGitHub(f"o GitHub não disse de que ponto de {ramo_base} a PR {numero} saiu")
    commits = cliente.todas(f"pulls/{numero}/commits")
    return {"base": saida, "commits": [commit["sha"] for commit in commits]}
