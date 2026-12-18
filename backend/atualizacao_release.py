from __future__ import annotations

import hashlib
import platform
import re
from dataclasses import dataclass
from pathlib import Path

import httpx

VINICIUS = "vinicius928e8r84/cloakbrowser-perfis"
REPOSITORIO = "aquilesneri/clocap-atualizacoes"
API = f"https://api.github.com/repos/{REPOSITORIO}/releases"
CABECALHOS = {"Accept": "application/vnd.github+json"}
VERSAO_DO_MANAGER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-teste\.(\d+))?$")
TAMANHO_MAXIMO = 800 * 1024 * 1024
LINHA_DA_SOMA = re.compile(r"^([0-9a-fA-F]{64}) [ *](.+)$")


class AtualizacaoRecusada(Exception):
    def __init__(self, mensagem: str, definitiva: bool = False) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.definitiva = definitiva


@dataclass(frozen=True)
class Lancamento:
    versao: str
    nome_do_dmg: str
    url_do_dmg: str
    url_das_somas: str
    tamanho: int
    soma_da_api: str | None


def ordem(versao: str | None) -> tuple[int, int, int, int, int] | None:
    achou = VERSAO_DO_MANAGER.match((versao or "").removeprefix("v"))
    if not achou:
        return None
    a, b, c, teste = achou.groups()
    return (int(a), int(b), int(c), 0 if teste else 1, int(teste or 0))


def mais_nova(nova: str | None, atual: str | None) -> bool:
    ordem_nova, ordem_atual = ordem(nova), ordem(atual)
    return ordem_nova is not None and ordem_atual is not None and ordem_nova > ordem_atual


def versao_valida(versao: str | None) -> bool:
    return ordem(versao) is not None


def _pedir(cliente: httpx.Client, url: str) -> httpx.Response:
    try:
        resposta = cliente.get(url, headers=CABECALHOS, follow_redirects=True, timeout=15.0)
        resposta.raise_for_status()
    except httpx.HTTPError as erro:
        raise AtualizacaoRecusada("Não consegui falar com o GitHub agora. O Manager tenta de novo sozinho.") from erro
    return resposta


def _sem_prefixo(soma: str | None) -> str | None:
    return soma.removeprefix("sha256:").lower() if soma else None


def nome_mac(versao: str, arquivos) -> str:
    prefixo = f"CloakBrowser-Manager-v{versao}"
    nativo = f"{prefixo}-{platform.machine()}.dmg"
    if platform.machine() in {"arm64", "x86_64"} and nativo in arquivos:
        return nativo
    return f"{prefixo}-universal.dmg"


def _lancamento(dados: dict, versao: str) -> Lancamento:
    ativos = {str(a.get("name")): a for a in dados.get("assets") or [] if isinstance(a, dict)}
    nome = nome_mac(versao, ativos)
    dmg, somas = ativos.get(nome), ativos.get("SHA256SUMS")
    if not dmg or not somas or not dmg.get("browser_download_url") or not somas.get("browser_download_url"):
        raise AtualizacaoRecusada(
            f"O lançamento {versao} no GitHub não traz o arquivo do Manager com o SHA256SUMS, então não atualizo.",
            definitiva=True,
        )
    return Lancamento(
        versao=versao,
        nome_do_dmg=nome,
        url_do_dmg=str(dmg["browser_download_url"]),
        url_das_somas=str(somas["browser_download_url"]),
        tamanho=int(dmg.get("size") or 0),
        soma_da_api=_sem_prefixo(dmg.get("digest")),
    )


def lancamento_da_versao(versao: str, cliente: httpx.Client) -> Lancamento:
    if not versao_valida(versao):
        raise AtualizacaoRecusada(f"A versão {versao} não é uma versão do Manager.", definitiva=True)
    dados = _pedir(cliente, f"{API}/tags/v{versao}").json()
    if dados.get("tag_name") != f"v{versao}" or dados.get("draft"):
        raise AtualizacaoRecusada("A publicação não corresponde à versão solicitada.", True)
    return _lancamento(dados, versao)


def ultimo_lancamento(cliente: httpx.Client) -> Lancamento | None:
    dados = _pedir(cliente, f"{API}/latest").json()
    versao = str(dados.get("tag_name") or "").removeprefix("v")
    if dados.get("prerelease") or dados.get("draft") or not versao_valida(versao):
        return None
    return _lancamento(dados, versao)


def soma_publicada(lancamento: Lancamento, cliente: httpx.Client) -> str:
    texto = _pedir(cliente, lancamento.url_das_somas).text
    publicadas = {}
    for linha in texto.splitlines():
        achou = LINHA_DA_SOMA.match(linha.strip())
        if achou:
            publicadas[achou.group(2)] = achou.group(1).lower()
    soma = publicadas.get(lancamento.nome_do_dmg)
    if soma is None:
        raise AtualizacaoRecusada(
            f"O SHA256SUMS do lançamento {lancamento.versao} não lista o arquivo do Manager, então não atualizo.",
            definitiva=True,
        )
    if lancamento.soma_da_api and lancamento.soma_da_api != soma:
        raise AtualizacaoRecusada(
            f"O SHA-256 do SHA256SUMS não bate com o que o GitHub registra para o lançamento {lancamento.versao}. "
            "Não atualizo.",
            definitiva=True,
        )
    return soma


def baixar_conferido(lancamento: Lancamento, destino: Path, cliente: httpx.Client, ao_andar=None) -> str:
    esperada = soma_publicada(lancamento, cliente)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parte")
    soma = hashlib.sha256()
    lidos = 0
    try:
        with cliente.stream("GET", lancamento.url_do_dmg, follow_redirects=True, timeout=60.0) as resposta:
            resposta.raise_for_status()
            with parcial.open("wb") as arquivo:
                for pedaco in resposta.iter_bytes(1024 * 256):
                    lidos += len(pedaco)
                    if lidos > TAMANHO_MAXIMO:
                        raise AtualizacaoRecusada("O arquivo do Manager passa do tamanho aceito. Não atualizo.", True)
                    soma.update(pedaco)
                    arquivo.write(pedaco)
                    if ao_andar:
                        ao_andar(lidos, lancamento.tamanho)
    except httpx.HTTPError as erro:
        parcial.unlink(missing_ok=True)
        raise AtualizacaoRecusada("O download do Manager parou no meio. O Manager tenta de novo sozinho.") from erro
    except AtualizacaoRecusada:
        parcial.unlink(missing_ok=True)
        raise
    if soma.hexdigest() != esperada:
        parcial.unlink(missing_ok=True)
        raise AtualizacaoRecusada(
            f"O arquivo baixado do Manager {lancamento.versao} não bate com o SHA-256 publicado. "
            "Apaguei o arquivo e não atualizo.",
            definitiva=True,
        )
    parcial.replace(destino)
    return esperada
