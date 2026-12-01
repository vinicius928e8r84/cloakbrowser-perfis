from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from .listas_sugestoes import sugestoes
from .servidor_transporte import ErroDeTransporte

PASTA = "comum/aquecimento"
ARQUIVO = "lista.json"
PRAZO_DA_RESERVA = 120
NOME_DA_VERSAO = re.compile(r"^v(\d{6})$")
CODIGO_DE_PAIS = re.compile(r"^[a-z]{2}$")
TAMANHO_MAXIMO_DO_TEXTO = 200
TIPOS = (
    "notícias",
    "compras só olhando",
    "vídeo",
    "referência",
    "clima e mapas",
    "esportes",
    "receitas e casa",
    "serviços públicos",
    "conteúdo adulto",
)
ILEGIVEL = "As listas no servidor estão ilegíveis, então não consegui mostrá-las."


class ListaInvalida(ValueError):
    pass


class RegistroIlegivel(ValueError):
    pass


class OutroSalvouAntes(RuntimeError):
    def __init__(self, atual: Versao | None):
        super().__init__("Outro Mac salvou as listas antes.")
        self.atual = atual


@dataclass(frozen=True)
class Versao:
    versao: int
    mac: str
    quando: str
    listas: dict


def _nome(numero: int) -> str:
    return f"{PASTA}/v{numero:06d}"


def _texto_do_item(bruto: object, onde: str) -> str:
    texto = bruto.strip() if isinstance(bruto, str) else ""
    if not texto:
        raise ListaInvalida(f"{onde}: há um item sem texto.")
    if len(texto) > TAMANHO_MAXIMO_DO_TEXTO or any(not c.isprintable() for c in texto):
        raise ListaInvalida(f"{onde}: o texto “{texto[:30]}” não pode ser usado.")
    return texto


def _item(bruto: object, onde: str, busca: bool) -> dict:
    if not isinstance(bruto, dict):
        raise ListaInvalida(f"{onde}: item inválido.")
    texto = _texto_do_item(bruto.get("texto"), onde)
    if bruto.get("tipo") not in TIPOS:
        raise ListaInvalida(f"{onde}: “{texto}” está sem um tipo válido.")
    item = {"texto": texto, "tipo": bruto["tipo"]}
    if busca:
        item["com_cidade"] = bruto.get("com_cidade") is True
    return item


def _itens(brutos: object, onde: str, busca: bool) -> list[dict]:
    if not isinstance(brutos, list):
        raise ListaInvalida(f"{onde}: lista inválida.")
    itens = [_item(bruto, onde, busca) for bruto in brutos]
    vistos: set[str] = set()
    for item in itens:
        chave = item["texto"].casefold()
        if chave in vistos:
            raise ListaInvalida(f"{onde}: “{item['texto']}” aparece mais de uma vez.")
        vistos.add(chave)
    return itens


def validar(listas: object) -> dict:
    if not isinstance(listas, dict) or "geral" not in listas:
        raise ListaInvalida("A lista geral é obrigatória e não pode ser tirada.")
    limpas = {}
    for codigo, lista in listas.items():
        if codigo != "geral" and not CODIGO_DE_PAIS.match(str(codigo)):
            raise ListaInvalida(f"“{codigo}” não é um país que eu conheça.")
        if not isinstance(lista, dict):
            raise ListaInvalida(f"{codigo}: lista inválida.")
        limpas[codigo] = {
            "sites": _itens(lista.get("sites"), f"{codigo} › sites", False),
            "buscas": _itens(lista.get("buscas"), f"{codigo} › buscas", True),
        }
    return limpas


def _agora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _numeros(pasta) -> list[int]:
    achados = (NOME_DA_VERSAO.match(nome) for nome in pasta.listar_registros(PASTA))
    return sorted(int(achado.group(1)) for achado in achados if achado)


def _ler(pasta, numero: int) -> Versao | None:
    dados = pasta.ler_registro(f"{_nome(numero)}/{ARQUIVO}")
    if dados is None:
        return None
    try:
        bruto = json.loads(dados)
        return Versao(numero, str(bruto["mac"]), str(bruto["quando"]), validar(bruto["listas"]))
    except (ValueError, KeyError, TypeError) as erro:
        raise RegistroIlegivel(ILEGIVEL) from erro


def lida(pasta, numero: int) -> Versao | None:
    return _ler(pasta, numero)


def legiveis(pasta) -> list[Versao]:
    achadas = []
    for numero in _numeros(pasta):
        try:
            achada = _ler(pasta, numero)
        except RegistroIlegivel:
            continue
        if achada is not None:
            achadas.append(achada)
    return achadas


def _recente(pasta, numero: int) -> bool:
    idade = pasta.idade_do_registro(_nome(numero))
    return idade is None or idade < PRAZO_DA_RESERVA


@dataclass(frozen=True)
class Exame:
    atual: Versao | None
    numeros: list[int]
    salvando: bool
    ilegivel: bool

    def proximo(self) -> int:
        return max(self.numeros, default=0) + 1


def _examinar(pasta) -> Exame:
    numeros = _numeros(pasta)
    salvando = ilegivel = False
    for numero in reversed(numeros):
        try:
            achada = _ler(pasta, numero)
        except RegistroIlegivel:
            ilegivel = True
            continue
        if achada is not None:
            return Exame(achada, numeros, salvando, ilegivel)
        salvando = salvando or _recente(pasta, numero)
    return Exame(None, numeros, salvando, ilegivel)


def ultima(pasta) -> Versao | None:
    exame = _examinar(pasta)
    if exame.atual is None and exame.ilegivel:
        raise RegistroIlegivel(ILEGIVEL)
    return exame.atual


def _gravar_na_vez(pasta, numero: int, mac: str, listas: dict) -> Versao | None:
    if not pasta.reservar(_nome(numero)):
        return None
    nova = Versao(numero, mac, _agora(), listas)
    try:
        pasta.gravar_registro(f"{_nome(numero)}/{ARQUIVO}", json.dumps(asdict(nova)).encode())
    except ErroDeTransporte:
        pasta.liberar_reserva(_nome(numero))
        raise
    return nova


def semear(pasta, mac: str) -> Versao | None:
    exame = _examinar(pasta)
    if exame.atual or exame.salvando or exame.ilegivel:
        return None
    return _gravar_na_vez(pasta, exame.proximo(), mac, validar(sugestoes()))


def salvar(pasta, mac: str, versao_da_tela: int, listas: object) -> Versao:
    limpas = validar(listas)
    exame = _examinar(pasta)
    atual = exame.atual
    if atual is not None and atual.versao > versao_da_tela:
        raise OutroSalvouAntes(atual)
    if exame.salvando:
        raise OutroSalvouAntes(None)
    nova = _gravar_na_vez(pasta, exame.proximo(), mac, limpas)
    if nova is None:
        atual = _examinar(pasta).atual
        raise OutroSalvouAntes(atual if atual and atual.versao > versao_da_tela else None)
    return nova
