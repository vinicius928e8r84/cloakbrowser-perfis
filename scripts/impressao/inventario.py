from __future__ import annotations

import hashlib
import json
from typing import Any

VERSAO = 1
INFORMATIVOS = {"janela"}
AUSENTE = "(ausente)"
CABECALHOS_IGNORADOS = {"host", "connection", "cookie", "content-length", "content-type", "origin", "referer"}
CABECALHOS_QUE_O_SITE_VE = {
    "user-agent", "accept", "accept-language", "accept-encoding", "upgrade-insecure-requests",
    "sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform", "sec-fetch-site", "sec-fetch-mode",
    "sec-fetch-dest", "sec-fetch-user", "dnt", "priority", "cache-control", "pragma",
}


def json_canonico(valor: Any) -> str:
    return json.dumps(valor, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hash_de(valor: Any) -> str:
    return hashlib.sha256(json_canonico(valor).encode("utf-8")).hexdigest()


def item_de(valor: Any, detalhe: Any = None, informativo: bool = False) -> dict[str, Any]:
    item: dict[str, Any] = {"hash": hash_de(valor), "valor": valor}
    if detalhe is not None:
        item["detalhe"] = detalhe
    if informativo:
        item["informativo"] = True
    return item


def cabecalhos_do_site(pares: list[tuple[str, str]]) -> dict[str, Any]:
    vistos = [(nome.lower(), valor) for nome, valor in pares if nome.lower() not in CABECALHOS_IGNORADOS]
    return {
        "ordem": [nome for nome, _ in vistos],
        "valores": {nome: valor for nome, valor in vistos if nome in CABECALHOS_QUE_O_SITE_VE},
    }


def montar(coletado: dict[str, Any], cabecalhos: dict[str, Any], rotulo: str, quando: str) -> dict[str, Any]:
    itens: dict[str, Any] = {}
    for nome, bruto in sorted(coletado.items()):
        bruto = bruto if isinstance(bruto, dict) and "valor" in bruto else {"valor": bruto}
        itens[nome] = item_de(bruto["valor"], bruto.get("detalhe"), nome in INFORMATIVOS)
    itens["cabecalhos"] = item_de(cabecalhos)
    return {"versao": VERSAO, "rotulo": rotulo, "coletado_em": quando, "itens": itens, "hash_geral": hash_geral(itens)}


def hash_geral(itens: dict[str, Any]) -> str:
    return hash_de({nome: item["hash"] for nome, item in sorted(itens.items()) if not item.get("informativo")})


def _achatar(valor: Any, prefixo: str = "") -> dict[str, Any]:
    if isinstance(valor, dict):
        achatado: dict[str, Any] = {}
        for chave, filho in valor.items():
            achatado.update(_achatar(filho, f"{prefixo}.{chave}" if prefixo else str(chave)))
        return achatado or {prefixo: {}}
    return {prefixo: valor}


def diferencas_do_item(a: Any, b: Any) -> list[tuple[str, Any, Any]]:
    achatado_a, achatado_b = _achatar(a), _achatar(b)
    return [
        (chave, achatado_a.get(chave, AUSENTE), achatado_b.get(chave, AUSENTE))
        for chave in sorted(set(achatado_a) | set(achatado_b))
        if achatado_a.get(chave, AUSENTE) != achatado_b.get(chave, AUSENTE)
    ]


def comparar(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    resultado = []
    for nome in sorted(set(a["itens"]) | set(b["itens"])):
        item_a, item_b = a["itens"].get(nome), b["itens"].get(nome)
        informativo = bool((item_a or item_b or {}).get("informativo"))
        igual = item_a is not None and item_b is not None and item_a["hash"] == item_b["hash"]
        resultado.append({
            "item": nome,
            "igual": igual,
            "informativo": informativo,
            "diferencas": [] if igual else diferencas_do_item(
                (item_a or {}).get("valor", "(item ausente)"), (item_b or {}).get("valor", "(item ausente)")
            ),
        })
    return resultado


def zerado(comparacao: list[dict[str, Any]]) -> bool:
    return all(linha["igual"] or linha["informativo"] for linha in comparacao)
