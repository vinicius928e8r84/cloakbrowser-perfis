from __future__ import annotations

SINGULAR = {"sites": "site", "buscas": "busca"}


def _chave(item: dict) -> tuple:
    return (item["texto"], item["tipo"], bool(item.get("com_cidade")))


def _linha(sinal: str, pais: str, o_que: str, item: dict | None = None) -> dict:
    linha = {"sinal": sinal, "pais": pais, "o_que": o_que, "texto": None, "tipo": None, "com_cidade": False}
    if item:
        linha.update(texto=item["texto"], tipo=item["tipo"], com_cidade=bool(item.get("com_cidade")))
    return linha


def _itens(sinal: str, pais: str, lista: dict) -> list[dict]:
    return [
        _linha(sinal, pais, SINGULAR[tipo_de_lista], item)
        for tipo_de_lista in SINGULAR
        for item in lista[tipo_de_lista]
    ]


def _mudancas_do_pais(pais: str, antes: dict, depois: dict) -> list[dict]:
    linhas = []
    for tipo_de_lista, o_que in SINGULAR.items():
        velhas = {_chave(item) for item in antes[tipo_de_lista]}
        novas = {_chave(item) for item in depois[tipo_de_lista]}
        linhas += [_linha("+", pais, o_que, i) for i in depois[tipo_de_lista] if _chave(i) not in velhas]
        linhas += [_linha("-", pais, o_que, i) for i in antes[tipo_de_lista] if _chave(i) not in novas]
    return linhas


def diferenca(antes: dict, depois: dict) -> list[dict]:
    linhas = []
    for pais, lista in depois.items():
        if pais not in antes:
            linhas.append(_linha("+", pais, "lista"))
            linhas += _itens("+", pais, lista)
        else:
            linhas += _mudancas_do_pais(pais, antes[pais], lista)
    linhas += [_linha("-", pais, "lista") for pais in antes if pais not in depois]
    return linhas
