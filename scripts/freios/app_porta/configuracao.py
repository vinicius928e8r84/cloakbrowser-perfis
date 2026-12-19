import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

ARQUIVO_PADRAO = "/etc/porteiro-app/config.json"
VARIAVEL_DO_ARQUIVO = "PORTEIRO_APP_CONFIG"
CHECKS = ("Registro da PR", "Freios")
PERMISSOES_DO_APP = {"checks": "write", "actions": "read", "pull_requests": "read", "contents": "read", "metadata": "read"}
PERMISSOES_DO_REGISTRO = {"pull_requests": "read", "checks": "read", "contents": "read", "actions": "read"}
PERMISSOES_DO_GIT = {"contents": "read"}
CAMPOS = ("app_id", "repositorio", "chave", "trabalho")
INTERVALO = 45
REVALIDAR_REGISTRO = 600
ESPERA_APOS_ERRO = 300
LIMITE_DOS_FREIOS = 1500
LIMITE_DO_REGISTRO = 120
LIMITE_DE_FERRAMENTAS = 900
QUEM_PODE_ABRIR = ("OWNER", "MEMBER", "COLLABORATOR")


class ErroDeConfiguracao(Exception):
    pass


@dataclass(frozen=True)
class Configuracao:
    app_id: str
    repositorio: str
    chave: Path
    trabalho: Path
    api_url: str = "https://api.github.com"
    git_url: str = ""

    @property
    def porta(self):
        return self.trabalho / "porta"

    @property
    def url_do_git(self):
        return self.git_url or f"https://github.com/{self.repositorio}.git"

    @property
    def nome_do_repositorio(self):
        return self.repositorio.split("/", 1)[1]


def caminho_do_arquivo(env):
    return Path(env.get(VARIAVEL_DO_ARQUIVO) or ARQUIVO_PADRAO).expanduser()


def dentro_de_repositorio(caminho):
    return any((pasta / ".git").exists() for pasta in [caminho.resolve(), *caminho.resolve().parents])


def conferir_a_chave(chave, trabalho):
    if not chave.is_file():
        raise ErroDeConfiguracao(f"a chave do App não está em {chave}")
    if stat.S_IMODE(chave.stat().st_mode) & 0o077:
        raise ErroDeConfiguracao(f"a chave {chave} tem permissão aberta demais: rode chmod 600 {chave}")
    if dentro_de_repositorio(chave):
        raise ErroDeConfiguracao(f"a chave {chave} está dentro de um repositório git: guarde-a em /etc/porteiro-app")
    if trabalho.resolve() in chave.resolve().parents:
        raise ErroDeConfiguracao(f"a chave {chave} está dentro da pasta de trabalho {trabalho}, que o serviço apaga e refaz")


def carregar(env):
    arquivo = caminho_do_arquivo(env)
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        raise ErroDeConfiguracao(f"não consegui ler a configuração {arquivo}: {erro}") from erro
    faltam = [campo for campo in CAMPOS if not dados.get(campo)]
    if faltam:
        raise ErroDeConfiguracao(f"a configuração {arquivo} não tem: {', '.join(faltam)}")
    if str(dados["repositorio"]).count("/") != 1:
        raise ErroDeConfiguracao("o campo repositorio é <dono>/<repo>")
    chave = Path(os.path.expanduser(dados["chave"]))
    trabalho = Path(os.path.expanduser(dados["trabalho"]))
    conferir_a_chave(chave, trabalho)
    return Configuracao(
        app_id=str(dados["app_id"]),
        repositorio=dados["repositorio"],
        chave=chave,
        trabalho=trabalho,
        api_url=dados.get("api_url", Configuracao.api_url),
        git_url=dados.get("git_url", ""),
    )
