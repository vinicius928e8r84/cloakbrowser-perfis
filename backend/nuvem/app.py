import os
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ..crm_erros import ErroDoCrm
from . import banco, conexao, contas, grupos, perfis


def erro(status, msg):
    return JSONResponse({"detail": msg}, status_code=status, headers={"Cache-Control": "no-store"})


def criar(db, origem, *, site=None, via="servidor", outra=""):
    url = urlsplit(origem)
    if url.scheme != "https" and (url.scheme != "http" or url.hostname not in ("localhost", "127.0.0.1")):
        raise ValueError("HTTPS obrigatório fora do teste local.")
    if not url.hostname or url.username or url.path or url.query or url.fragment:
        raise ValueError("Defina a origem sem caminho.")
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    cfg = app.state
    cfg.db, cfg.https = db, url.scheme == "https"
    cfg.cookie = "__Host-clocap_nuvem" if cfg.https else f"local_clocap_nuvem_{url.port}"
    cfg.limite = contas.Limitador()
    conexao.configurar(cfg, origem, via, outra)

    @app.middleware("http")
    async def proteger(request: Request, call_next):
        if request.headers.get("host") != url.netloc:
            return erro(400, "Endereço inválido.")
        if request.method not in ("GET", "HEAD"):
            troca = request.url.path == conexao.RECEBER and request.method == "POST"
            if troca:
                if not cfg.outra or request.headers.get("origin") != cfg.outra:
                    return erro(403, "Origem recusada.")
            elif request.headers.get("origin") != origem or request.headers.get("x-clocap") != "web":
                return erro(403, "Origem recusada.")
            pacote = request.url.path.endswith("/pacote") and request.method == "PUT"
            maximo = perfis.PACOTE_MAX if pacote else 65536
            tamanho = request.headers.get("content-length", "0" if request.method == "DELETE" else "")
            if not tamanho.isdecimal() or len(tamanho) > 10 or int(tamanho) > maximo:
                return erro(413, "Tamanho da requisição inválido.")
            tipo = "application/octet-stream" if pacote else "application/json"
            if troca:
                tipo = "application/x-www-form-urlencoded"
            if int(tamanho) and request.headers.get("content-type", "").split(";")[0] != tipo:
                return erro(415, "Formato inválido.")
        resposta = await call_next(request)
        resposta.headers.update({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin",
            "X-Frame-Options": "DENY", "Cache-Control": "no-store",
            "Content-Security-Policy": f"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            f"form-action 'self' {cfg.outra}; connect-src 'self' {cfg.outra}; img-src 'self' data:; style-src 'self' 'unsafe-inline'"})
        return resposta

    @app.exception_handler(ErroDoCrm)
    def crm(request, exc):
        return erro(exc.status, str(exc))

    @app.exception_handler(RequestValidationError)
    def invalido(request, exc):
        return erro(422, "Confira os campos informados.")

    @app.get("/v1/saude")
    def saude():
        with db.abrir() as c:
            return {"ok": bool(c.execute("SELECT 1 FROM selo").fetchone())}

    app.include_router(contas.router, prefix="/v1")
    app.include_router(conexao.router, prefix="/v1")
    app.include_router(grupos.router, prefix="/v1")
    app.include_router(perfis.router, prefix="/v1")
    if site:
        app.mount("/", StaticFiles(directory=Path(site), html=True), name="web")
    return app


def servidor():
    if os.environ["NUVEM_MODO"] != "cliente":
        raise ValueError("O portal só admite sessões de cliente.")
    return criar(banco.configurado(), os.environ["NUVEM_ORIGEM"], site=os.environ["NUVEM_SITE"],
                 via=os.getenv("NUVEM_VIA", "servidor"), outra=os.getenv("NUVEM_OUTRA", ""))
