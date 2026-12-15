from __future__ import annotations

import re
import unicodedata
from secrets import token_hex
from typing import Literal
from urllib.parse import quote, urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import modelos_da_ia

router = APIRouter(prefix="/api/credenciais/evomi")
API = "https://api.evomi.com/public"
PRODUTOS = {"rp": "rp", "rpc": "rpc", "mp": "mp", "dcp": "sdc", "sdc": "sdc", "static_residential": "static-residential"}
Produto = Literal["rp", "rpc", "mp", "sdc", "static-residential"]
Protocolo = Literal["http", "socks5"]
LOCAIS = {"localhost", "127.0.0.1", "::1"}


class Pedido(BaseModel):
    produto: Produto
    protocolo: Protocolo
    quantidade: int = Field(default=1, ge=1, le=100)


class Localizacao(BaseModel):
    interromper_na_queda: bool = False
    country: str = Field(default="", max_length=100)
    city: str = Field(default="", max_length=150)
    region: str = Field(default="", max_length=150)


def _chave(request: Request) -> str:
    if not request.client or request.client.host not in LOCAIS or request.url.hostname not in LOCAIS:
        raise HTTPException(403, "Abra as configurações no painel local para consultar a Evomi.")
    chave = modelos_da_ia.chave_do_provedor("evomi")
    if not chave:
        raise HTTPException(409, "Guarde a chave da Evomi antes de consultar os proxies.")
    return chave


def _consultar(chave: str, caminho: str = "", params: dict | None = None) -> httpx.Response:
    try:
        resposta = httpx.get(API + caminho, headers={"x-apikey": chave}, params=params, timeout=15)
        resposta.raise_for_status()
        return resposta
    except httpx.HTTPStatusError as erro:
        status = erro.response.status_code
        if status in (401, 403):
            raise HTTPException(422, "A Evomi recusou a chave ou o acesso ao produto.") from None
        if status in (400, 404):
            raise HTTPException(422, "Esse produto está indisponível na Evomi. Confira o plano e o saldo.") from None
        if status == 429:
            raise HTTPException(429, "A Evomi limitou as consultas. Aguarde e tente novamente.") from None
        raise HTTPException(502, "A Evomi está indisponível no momento.") from None
    except httpx.RequestError:
        raise HTTPException(502, "Não consegui conectar à Evomi.") from None


def _produtos(chave: str) -> dict:
    retorno = _consultar(chave)
    try:
        dados = retorno.json()
        produtos = dados["products"]
        if dados.get("success") is not True or not isinstance(produtos, dict):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise HTTPException(502, "A Evomi retornou uma lista de produtos inválida.") from None

    return produtos


@router.get("/proxies")
def listar(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    produtos = _produtos(_chave(request))
    resultado = {}
    for codigo, produto in produtos.items():
        tipo = PRODUTOS.get(codigo)
        if not tipo or not isinstance(produto, dict):
            continue
        if tipo == "static-residential" and not produto.get("packages"):
            continue
        if tipo != "static-residential" and not all(produto.get(c) for c in ("username", "password", "endpoint")):
            continue
        saldo = produto.get("balance_mb")
        resultado[tipo] = {
            "produto": tipo,
            "saldo_mb": saldo if type(saldo) in (int, float) else None,
        }
    return list(resultado.values())


def _proxy_valido(proxy: str, protocolo: str) -> bool:
    if any(c.isspace() for c in proxy):
        return False
    try:
        url = urlsplit(proxy)
        return bool(
            url.scheme == protocolo and url.hostname and url.port and url.username and url.password
            and not (url.path or url.query or url.fragment)
        )
    except ValueError:
        return False


@router.post("/proxies")
def puxar(pedido: Pedido, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    retorno = _consultar(_chave(request), "/generate", {
        "product": pedido.produto,
        "protocol": pedido.protocolo,
        "amount": pedido.quantidade,
        "format": 1,
        "prepend_protocol": "true",
    })
    proxies = [linha.strip() for linha in retorno.text.splitlines() if linha.strip()]
    if not proxies or not all(_proxy_valido(proxy, pedido.protocolo) for proxy in proxies):
        raise HTTPException(502, "A Evomi não retornou os endereços no formato esperado.") from None
    return {"proxies": proxies}


def _local_alvo(valor: str) -> str:
    if valor.strip().casefold() in {"random", "aleatório"}:
        return ""
    ascii_ = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", ".", ascii_.lower()).strip(".")


def _residencial_com_socks(produtos: dict) -> tuple[str, int, str, str]:
    for codigo in ("rpc", "rp"):
        plano = produtos.get(codigo)
        if not isinstance(plano, dict):
            continue
        saldo = plano.get("balance_mb")
        if type(saldo) in (int, float) and saldo <= 0:
            continue
        portas = plano.get("ports")
        porta = portas.get("socks5") if isinstance(portas, dict) else None
        host, usuario, senha = (plano.get(campo) for campo in ("endpoint", "username", "password"))
        if not all(isinstance(valor, str) and valor for valor in (host, usuario, senha)):
            continue
        if type(porta) is not int or not 1 <= porta <= 65535 or not re.fullmatch(
            r"[A-Za-z0-9.-]+\.(?:evomi\.com|evomi-proxy\.com)", host, re.I,
        ):
            continue
        return host, porta, usuario, senha
    raise HTTPException(422, "A Evomi não retornou um plano residencial SOCKS5 com tráfego disponível.")


@router.post("/proxies/push")
def push(localizacao: Localizacao, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    host, porta, usuario, senha = _residencial_com_socks(_produtos(_chave(request)))
    pais = localizacao.country.strip().upper()
    filtros = {
        "country": pais if re.fullmatch("[A-Z]{2}", pais) else "",
        "city": _local_alvo(localizacao.city),
        "region": _local_alvo(localizacao.region),
    }
    codigo = token_hex(4)
    parametros = [f"lockedsession-{codigo}"] if localizacao.interromper_na_queda else [f"session-{codigo}", "lifetime-1440"]
    parametros.append("mode-quality")
    parametros.extend(f"{campo}-{valor}" for campo, valor in filtros.items() if valor)
    senha_configurada = "_".join((senha, *parametros))
    return {"proxy": f"socks5://{host}:{porta}:{quote(usuario, safe='')}:{quote(senha_configurada, safe='')}"}
