from dataclasses import dataclass

from scripts.freios.contexto import casa
from scripts.porteiro import diferenca, inventario

APAGADO = "teste apagado ou renomeado"
SUMIU = "caso de teste sumiu"
PULO = "teste pulado"
ILEGIVEL = "arquivo de teste que não dá para ler"
CONFIGURACAO = "configuração dos testes mudou"
APOIO = "apoio dos testes mudou"
MENOS = "o teste alterado confere menos do que na main"
FALHA = "a versão da main do teste falha no código da PR"
FRACO = "o teste alterado deixa viver um mutante que a versão da main matava"


@dataclass(frozen=True, order=True)
class Pedido:
    motivo: str
    arquivo: str
    detalhe: str = ""


def _e_configuracao(caminho, globs):
    return any(casa(glob, caminho) for glob in globs)


def _do_arquivo_apagado(raiz, base, caminho):
    casos = inventario.casos(caminho, diferenca.texto(raiz, base, caminho) or "")
    quantos = sum(casos.values()) if casos is not None else 0
    return [Pedido(APAGADO, caminho, f"{quantos} caso(s) na main")]


def _das_conferencias(caminho, antes, depois):
    de_antes, de_depois = inventario.conferencias(caminho, antes) or {}, inventario.conferencias(caminho, depois) or {}
    perderam = [nome for nome in sorted(de_antes) if nome in de_depois and de_depois[nome] < de_antes[nome]]
    return [Pedido(MENOS, caminho, f"{nome}: de {de_antes[nome]} para {de_depois[nome]} conferência(s)") for nome in perderam]


def _do_arquivo_mudado(raiz, base, head, caminho):
    antes = diferenca.texto(raiz, base, caminho) or ""
    depois = diferenca.texto(raiz, head, caminho) or ""
    casos_de_antes, casos_de_depois = inventario.casos(caminho, antes), inventario.casos(caminho, depois)
    pulos_de_antes, pulos_de_depois = inventario.pulos(caminho, antes), inventario.pulos(caminho, depois)
    if casos_de_depois is None or pulos_de_depois is None:
        return [Pedido(ILEGIVEL, caminho, "a versão da PR não compila")]
    sumidos = (casos_de_antes if casos_de_antes is not None else casos_de_depois) - casos_de_depois
    pedidos = [Pedido(SUMIU, caminho, nome) for nome in sorted(sumidos)]
    novos = pulos_de_depois - (pulos_de_antes if pulos_de_antes is not None else pulos_de_depois)
    pedidos += [Pedido(PULO, caminho, f"{marca} (+{vezes})") for marca, vezes in sorted(novos.items())]
    return pedidos + _das_conferencias(caminho, antes, depois)


def _do_apoio(raiz, base, head, mudanca):
    if mudanca.estado == "D":
        return [Pedido(APOIO, mudanca.caminho, "apagado")]
    apagadas = diferenca.linhas_apagadas(raiz, base, head, mudanca.caminho)
    return [Pedido(APOIO, mudanca.caminho, f"{apagadas} linha(s) da main trocada(s) ou apagada(s)")] if apagadas else []


def _da_mudanca(raiz, base, head, mudanca, globs):
    caminho = mudanca.caminho
    if _e_configuracao(caminho, globs):
        return [Pedido(CONFIGURACAO, caminho, {"A": "arquivo novo", "D": "apagado"}.get(mudanca.estado, "alterado"))]
    if mudanca.estado == "A" or not inventario.e_de_teste(caminho):
        return []
    if not inventario.e_arquivo_de_casos(caminho):
        return _do_apoio(raiz, base, head, mudanca)
    if mudanca.estado == "D":
        return _do_arquivo_apagado(raiz, base, caminho)
    return _do_arquivo_mudado(raiz, base, head, caminho)


def comparar(raiz, base, head, globs_de_configuracao):
    pedidos = []
    for mudanca in diferenca.mudancas(raiz, base, head):
        pedidos += _da_mudanca(raiz, base, head, mudanca, globs_de_configuracao)
    return sorted(pedidos)
