from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

MODELO = Path(__file__).with_name("politica_modelo.hujson")
FASES = ("teste", "depois")
CAMPOS = ("DONO", "SOCIO", "IP_VPS", "IP_OUTRO_APARELHO")
RAIZ_DA_API = "https://api.tailscale.com/api/v2/tailnet/-"
MARCADOR = re.compile(r"@@([A-Z]+)-(INICIO|FIM)@@")
EMAIL = re.compile(r"^[^@\s{}]+@[^@\s{}]+\.[^@\s{}]+$")
IP = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")

USO = """Gera, valida e grava a política da rede privada do teste com os dois Macs.

A configuração é um arquivo de linhas CHAVE=valor, fora do repositório, com DONO, SOCIO (logins), IP_VPS e IP_OUTRO_APARELHO (um aparelho do dono que NÃO é a VPS, para provar que ele não alcança o Mac do sócio).
A chave da API é lida de um arquivo com a linha TS_API_KEY=... e nunca é impressa.

  gerar    imprime a política da fase (teste ou depois)
  validar  manda a política ao Tailscale para ele rodar os testes dela, sem gravar
  provar   valida a fase e confere que políticas estragadas de propósito são recusadas
  aplicar  guarda a política de hoje na pasta de backup, valida e grava (só se a de hoje não mudou no meio)
"""


class ErroDePolitica(Exception):
    pass


def ler_linhas(texto: str) -> dict[str, str]:
    valores = {}
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, _, valor = linha.partition("=")
            valores[chave.strip()] = valor.strip().strip("'\"")
    return valores


def ler_configuracao(texto: str) -> dict[str, str]:
    valores = ler_linhas(texto)
    faltam = [c for c in CAMPOS if not valores.get(c)]
    if faltam:
        raise ErroDePolitica("Faltam na configuração: " + ", ".join(faltam))
    for campo in ("DONO", "SOCIO"):
        if not EMAIL.match(valores[campo]):
            raise ErroDePolitica(f"{campo} precisa ser um login com @.")
    for campo in ("IP_VPS", "IP_OUTRO_APARELHO"):
        if not IP.match(valores[campo]):
            raise ErroDePolitica(f"{campo} precisa ser um endereço IPv4 da rede privada.")
    if valores["IP_VPS"] == valores["IP_OUTRO_APARELHO"]:
        raise ErroDePolitica("IP_OUTRO_APARELHO tem de ser outro aparelho, não a VPS.")
    return {c: valores[c] for c in CAMPOS}


def filtrar_fase(texto: str, fase: str) -> str:
    if fase not in FASES:
        raise ErroDePolitica("A fase é teste ou depois.")
    mantidas, dentro = [], None
    for linha in texto.splitlines():
        achado = MARCADOR.search(linha)
        if achado:
            nome, ponta = achado.group(1).lower(), achado.group(2)
            if nome not in FASES:
                raise ErroDePolitica(f"Marcador desconhecido: {achado.group(0)}")
            dentro = nome if ponta == "INICIO" else None
            continue
        if dentro is None or dentro == fase:
            mantidas.append(linha)
    return "\n".join(mantidas) + "\n"


def preencher(texto: str, configuracao: dict[str, str]) -> str:
    for campo, valor in configuracao.items():
        texto = texto.replace("{{" + campo + "}}", valor)
    return texto


def gerar(fase: str, configuracao: dict[str, str], modelo: str | None = None) -> str:
    texto = preencher(filtrar_fase(modelo if modelo is not None else MODELO.read_text(encoding="utf-8"), fase), configuracao)
    sobra = re.findall(r"\{\{[A-Z_]+\}\}", texto)
    if sobra:
        raise ErroDePolitica("Sobrou no modelo: " + ", ".join(sorted(set(sobra))))
    return texto


MUTACOES = {
    "o sócio alcança tudo": ("grants", '{"src": ["{{SOCIO}}"], "dst": ["*"], "ip": ["*"]},'),
    "outro aparelho do dono alcança o Mac do sócio": ("grants", '{"src": ["{{IP_OUTRO_APARELHO}}"], "dst": ["tag:socio-mac"], "ip": ["tcp:22"]},'),
    "o sócio entra como administrador": ("ssh", '{"action": "accept", "src": ["{{SOCIO}}"], "dst": ["tag:perfis"], "users": ["root"]},'),
    "o servidor dos perfis alcança o dono": ("grants", '{"src": ["tag:perfis"], "dst": ["{{DONO}}"], "ip": ["*"]},'),
    "o dono alcança o Mac do sócio": ("grants", '{"src": ["{{DONO}}"], "dst": ["{{SOCIO}}", "tag:socio-mac"], "ip": ["*"]},'),
    "o sócio alcança a VPS": ("grants", '{"src": ["{{SOCIO}}"], "dst": ["{{IP_VPS}}"], "ip": ["tcp:22"]},'),
}
MUTACAO_SO_DEPOIS = {
    "a VPS alcança o Mac do sócio": ("grants", '{"src": ["{{IP_VPS}}"], "dst": ["tag:socio-mac"], "ip": ["tcp:22"]},'),
}


def estragar(politica: str, secao: str, linha: str) -> str:
    abertura = f'"{secao}": ['
    if abertura not in politica:
        raise ErroDePolitica(f"Não achei a seção {secao}.")
    return politica.replace(abertura, abertura + "\n" + linha, 1)


class Api:
    def __init__(self, chave: str, abrir=urllib.request.urlopen):
        self._autorizacao = "Basic " + base64.b64encode(f"{chave}:".encode()).decode()
        self._abrir = abrir

    def _pedir(self, metodo: str, caminho: str, corpo: str | None = None, cabecalhos: dict | None = None):
        pedido = urllib.request.Request(
            RAIZ_DA_API + caminho,
            data=None if corpo is None else corpo.encode("utf-8"),
            method=metodo,
            headers={"Authorization": self._autorizacao, **(cabecalhos or {})},
        )
        try:
            with self._abrir(pedido, timeout=30) as resposta:
                return resposta.status, resposta.read().decode("utf-8"), dict(resposta.headers)
        except urllib.error.HTTPError as erro:
            return erro.code, erro.read().decode("utf-8", "replace"), dict(erro.headers)

    def politica_de_hoje(self) -> tuple[str, str]:
        status, corpo, cabecalhos = self._pedir("GET", "/acl", cabecalhos={"Accept": "application/hujson"})
        if status != 200:
            raise ErroDePolitica(f"Não consegui ler a política de hoje (HTTP {status}).")
        return corpo, cabecalhos.get("ETag") or cabecalhos.get("Etag") or ""

    def validar(self, politica: str) -> tuple[bool, str]:
        status, corpo, _ = self._pedir("POST", "/acl/validate", politica, {"Content-Type": "application/hujson"})
        if status == 200 and corpo.strip() in ("", "{}"):
            return True, ""
        return False, resumir_recusa(corpo, status)

    def gravar(self, politica: str, etag: str) -> None:
        cabecalhos = {"Content-Type": "application/hujson"}
        if etag:
            cabecalhos["If-Match"] = etag
        status, corpo, _ = self._pedir("POST", "/acl", politica, cabecalhos)
        if status != 200:
            raise ErroDePolitica(f"O Tailscale recusou gravar: {resumir_recusa(corpo, status)}")


def resumir_recusa(corpo: str, status: int) -> str:
    try:
        dados = json.loads(corpo)
    except ValueError:
        return f"HTTP {status}"
    partes = [str(dados.get("message", f"HTTP {status}"))]
    for item in dados.get("data") or []:
        for erro in item.get("errors") or []:
            partes.append(str(erro))
    return " | ".join(partes)


def ler_chave(texto: str) -> str:
    chave = ler_linhas(texto).get("TS_API_KEY")
    if not chave:
        raise ErroDePolitica("O arquivo da chave não tem a linha TS_API_KEY=.")
    return chave


def provar(api: Api, fase: str, configuracao: dict[str, str], dizer=print) -> bool:
    boa = gerar(fase, configuracao)
    aceita, motivo = api.validar(boa)
    dizer(f"{'OK' if aceita else 'FALHOU'}: a política da fase {fase} passa nos testes dela" + ("" if aceita else f" ({motivo})"))
    tudo = aceita
    casos = dict(MUTACOES)
    if fase == "depois":
        casos.update(MUTACAO_SO_DEPOIS)
    for nome, (secao, linha) in casos.items():
        aceita_estragada, motivo = api.validar(estragar(boa, secao, preencher(linha, configuracao)))
        recusada = not aceita_estragada and "test" in motivo
        dizer(f"{'OK' if recusada else 'FALHOU'}: política estragada ({nome}) é recusada")
        tudo = tudo and recusada
    return tudo


def guardar_backup(politica: str, pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"politica-antes-{datetime.now():%Y%m%d-%H%M%S}.hujson"
    destino.write_text(politica, encoding="utf-8")
    return destino


def aplicar(api: Api, fase: str, configuracao: dict[str, str], pasta_do_backup: Path, dizer=print) -> None:
    nova = gerar(fase, configuracao)
    aceita, motivo = api.validar(nova)
    if not aceita:
        raise ErroDePolitica(f"A política da fase {fase} não passou nos testes: {motivo}")
    de_hoje, etag = api.politica_de_hoje()
    dizer(f"backup da política de hoje: {guardar_backup(de_hoje, pasta_do_backup).name}")
    api.gravar(nova, etag)
    dizer(f"gravada: política da fase {fase}")


def principal(argv: list[str] | None = None, api_de=None) -> int:
    analisador = argparse.ArgumentParser(description=USO, formatter_class=argparse.RawDescriptionHelpFormatter)
    analisador.add_argument("comando", choices=("gerar", "validar", "provar", "aplicar"))
    analisador.add_argument("--fase", choices=FASES, required=True)
    analisador.add_argument("--config", type=Path, required=True)
    analisador.add_argument("--chave-api", type=Path)
    analisador.add_argument("--backup", type=Path)
    pedido = analisador.parse_args(argv)
    try:
        configuracao = ler_configuracao(pedido.config.read_text(encoding="utf-8"))
        if pedido.comando == "gerar":
            sys.stdout.write(gerar(pedido.fase, configuracao))
            return 0
        if pedido.chave_api is None:
            raise ErroDePolitica("Falta --chave-api.")
        api = (api_de or Api)(ler_chave(pedido.chave_api.read_text(encoding="utf-8")))
        if pedido.comando == "validar":
            aceita, motivo = api.validar(gerar(pedido.fase, configuracao))
            print("OK: a política passa nos testes dela" if aceita else f"FALHOU: {motivo}")
            return 0 if aceita else 1
        if pedido.comando == "provar":
            return 0 if provar(api, pedido.fase, configuracao) else 1
        if pedido.backup is None:
            raise ErroDePolitica("Falta --backup (a pasta onde guardar a política de hoje).")
        aplicar(api, pedido.fase, configuracao, pedido.backup)
        return 0
    except (ErroDePolitica, OSError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(principal())
