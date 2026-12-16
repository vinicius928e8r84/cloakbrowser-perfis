from __future__ import annotations

import logging
from urllib.parse import urlparse

from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .browser_instance import browser_mgr

logger = logging.getLogger("cloakbrowser.manager")

NOMES_LOCAIS = frozenset({"127.0.0.1", "localhost", "::1"})
METODOS_QUE_MUDAM_ESTADO = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _same_origin_request(request: HTTPConnection) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True
    host = request.headers.get("host")
    if not host:
        return True
    try:
        parsed = urlparse(origin)
        origin_host = parsed.hostname or ""
        origin_port = parsed.port
    except ValueError:
        return False
    if ":" in origin_host:
        origin_host = f"[{origin_host}]"
    if origin_port and origin_port not in (80, 443):
        origin_netloc = f"{origin_host}:{origin_port}"
    else:
        origin_netloc = origin_host
    host_normalized = host
    if host.endswith(":80") or host.endswith(":443"):
        host_normalized = host.rsplit(":", 1)[0]
    return origin_netloc == host_normalized


def host_local(host: str | None) -> bool:
    if not host:
        return False
    try:
        return urlparse(f"//{host}").hostname in NOMES_LOCAIS
    except ValueError:
        return False


def pedido_local(scope: Scope) -> bool:
    conexao = HTTPConnection(scope)
    if not host_local(conexao.headers.get("host")):
        return False
    return scope.get("method") not in METODOS_QUE_MUDAM_ESTADO or _same_origin_request(conexao)


class OrigemLocalMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] not in ("http", "websocket") or not browser_mgr.runtime.is_native or pedido_local(scope):
            await self.app(scope, receive, send)
            return
        conexao = HTTPConnection(scope)
        logger.warning(
            "Pedido recusado: host=%s origin=%s", conexao.headers.get("host"), conexao.headers.get("origin")
        )
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 4403, "reason": "Host not allowed"})
            return
        await JSONResponse({"detail": "Pedido de fora do Manager recusado"}, status_code=403)(scope, receive, send)
