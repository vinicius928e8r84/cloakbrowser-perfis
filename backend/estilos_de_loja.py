from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from . import database
from .informacoes_usuario_routes import StoreInfo

ARQUIVO = "estilos-de-loja.json"
_TRAVA = threading.Lock()


class EstiloDeLoja(BaseModel):
    id: str
    nome: str
    criado_em: str
    platform: Literal["shopify", "web"]
    category: Literal["info", "nutra", "fisico"]
    format: Literal["vitrine", "checkout"]
    store_info: StoreInfo


class NomeDeEstiloRepetido(ValueError):
    pass


def _caminho() -> Path:
    return database.DATA_DIR / ARQUIVO


def _ler() -> list[EstiloDeLoja]:
    try:
        dados = json.loads(_caminho().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    return [EstiloDeLoja.model_validate(item) for item in dados]


def _gravar(estilos: list[EstiloDeLoja]) -> None:
    caminho = _caminho()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(dir=str(caminho.parent), suffix=".tmp")
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
            json.dump([estilo.model_dump(mode="json") for estilo in estilos], arquivo,
                      ensure_ascii=False, indent=2)
        os.replace(temporario, caminho)
    except BaseException:
        try:
            os.unlink(temporario)
        except OSError:
            pass
        raise


def listar() -> list[EstiloDeLoja]:
    with _TRAVA:
        return _ler()


def assinatura(platform: str, category: str, format: str, store_info: StoreInfo) -> str:
    dados = {
        "platform": platform, "category": category, "format": format,
        "store_info": store_info.model_dump(mode="json", exclude={"store_theme"}),
    }
    return sha256(json.dumps(dados, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def cadastrado(platform: str, category: str, format: str, store_info: StoreInfo) -> bool:
    alvo = assinatura(platform, category, format, store_info)
    return any(assinatura(estilo.platform, estilo.category, estilo.format, estilo.store_info) == alvo
               for estilo in listar())


def cadastrar(nome: str, platform: str, category: str, format: str,
              store_info: StoreInfo) -> EstiloDeLoja:
    limpo = nome.strip()
    if not 1 <= len(limpo) <= 80:
        raise ValueError("O nome do estilo precisa ter de 1 a 80 caracteres.")
    with _TRAVA:
        estilos = _ler()
        if any(estilo.nome.casefold() == limpo.casefold() for estilo in estilos):
            raise NomeDeEstiloRepetido("Já existe um estilo com esse nome.")
        estilo = EstiloDeLoja(
            id=uuid.uuid4().hex, nome=limpo,
            criado_em=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            platform=platform, category=category, format=format, store_info=store_info,
        )
        estilos.append(estilo)
        _gravar(estilos)
        return estilo
