from __future__ import annotations

import re

import httpx

BASE_URL = "https://api.venice.ai/api/v1"
PREFIXO = "venice:"
_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,199}")


def modelo_da_api(modelo: str | None) -> str | None:
    if isinstance(modelo, str) and modelo.startswith(PREFIXO):
        nome = modelo[len(PREFIXO):]
        if _ID.fullmatch(nome):
            return nome
    return None


def listar_modelos(chave: str) -> dict[str, dict[str, str]]:
    resposta = httpx.get(
        BASE_URL + "/models", params={"type": "all"},
        headers={"Authorization": f"Bearer {chave}"}, timeout=8.0,
    )
    resposta.raise_for_status()
    dados = resposta.json()["data"]
    if not isinstance(dados, list):
        raise ValueError("Catálogo de modelos inválido.")
    modelos: dict[str, dict[str, str]] = {tipo: {} for tipo in ("text", "image", "video")}
    for item in dados:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        tipo = item.get("type")
        id_modelo = PREFIXO + item["id"]
        spec = item.get("model_spec") or {}
        if tipo not in modelos or not modelo_da_api(id_modelo) or spec.get("offline"):
            continue
        nome = spec.get("name")
        modelos[tipo][id_modelo] = nome if isinstance(nome, str) and nome.strip() else item["id"]
    return {tipo: dict(sorted(itens.items(), key=lambda item: item[1].casefold())) for tipo, itens in modelos.items()}
