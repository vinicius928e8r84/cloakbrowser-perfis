import hashlib
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from .banco import agora, evento
from .contas import Conta, vigente, gravar_cookie, permite_tailscale

router = APIRouter()
RECEBER = "/v1/conexao/receber"


def configurar(cfg, origem, via, outra):
    if via not in ("servidor", "tailscale") or (via == "tailscale" and not outra):
        raise ValueError("Endereço de conexão incompleto.")
    for endereco, rede in ((origem, via), (outra, "tailscale" if via == "servidor" else "servidor")):
        if not endereco:
            continue
        url = urlsplit(endereco)
        if not re.fullmatch(r"https?://[a-z0-9.-]+(:[0-9]{1,5})?", endereco) or not url.hostname:
            raise ValueError("Use apenas o endereço configurado da instalação.")
        if not cfg.https:
            if url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1"}:
                raise ValueError("Teste local exige endereços locais.")
        elif url.scheme != "https" or (rede == "tailscale") != url.hostname.endswith(".ts.net"):
            raise ValueError("Defina o endereço HTTPS correspondente à rede.")
    if origem == outra:
        raise ValueError("As duas conexões devem ter origens distintas.")
    cfg.via, cfg.outra = via, outra
    cfg.origem = origem


def hash_texto(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


@router.get("/conexao")
def estado(request: Request, a: Conta):
    cfg = request.app.state
    linha = a.c.execute("SELECT via FROM preferencia_conexao WHERE pessoa=?", (a.id,)).fetchone()
    return {"ativa": cfg.via, "preferida": linha[0] if linha and a.tailscale else cfg.via,
            "alternativa": (cfg.outra or None) if a.tailscale else None,
            "tailscale": a.tailscale, "simulacao": not cfg.https}


@router.get("/conexao/verificar")
def verificar(request: Request, response: Response):
    cfg = request.app.state
    if not cfg.outra or request.headers.get("origin") != cfg.outra:
        raise HTTPException(403, "Origem recusada.")
    response.headers["Access-Control-Allow-Origin"] = cfg.outra
    response.headers["Vary"] = "Origin"
    with cfg.db.abrir() as c:
        c.execute("SELECT 1 FROM selo").fetchone()
    return {"via": cfg.via}


def preferir(c, pessoa, via):
    c.execute("""INSERT INTO preferencia_conexao VALUES (?,?)
        ON CONFLICT(pessoa) DO UPDATE SET via=excluded.via""", (pessoa, via))


@router.put("/conexao/preferir")
def salvar(request: Request, a: Conta):
    preferir(a.c, a.id, request.app.state.via)
    return {"ok": True}


@router.post("/conexao/trocar")
def trocar(request: Request, a: Conta):
    cfg = request.app.state
    if not cfg.outra:
        raise HTTPException(409, "Conexão alternativa não configurada.")
    if not a.tailscale:
        raise HTTPException(403, "Use o servidor HTTPS para acessar o Clocap.")
    codigo = secrets.token_urlsafe(32)
    t = int(time.time())
    a.c.execute("DELETE FROM troca_conexao WHERE vence<=?", (t,))
    a.c.execute("INSERT OR REPLACE INTO troca_conexao VALUES (?,?,?,?)",
                (a.sessao, hash_texto(codigo), cfg.outra, t + 30))
    return {"codigo": codigo}


@router.post("/conexao/receber")
async def receber(request: Request):
    cfg = request.app.state
    campos = parse_qs((await request.body()).decode("ascii", errors="replace"))
    codigo = campos.get("codigo", [""])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", codigo):
        raise HTTPException(400, "Troca inválida.")
    with cfg.db.abrir() as c:
        c.execute("BEGIN IMMEDIATE")
        p = c.execute("""SELECT p.id,p.ativo,p.deve_trocar_senha,p.papel,s.id sid,v.manter FROM troca_conexao t
          JOIN sessions s ON s.id=t.sessao JOIN people p ON p.id=s.pessoa_id
          JOIN dispositivos d ON d.sessao=s.id JOIN via_sessao v ON v.sessao=s.id
          WHERE t.resumo=? AND t.destino=? AND t.vence>? AND s.expira_em>? AND s.revogada_em IS NULL
            AND d.privado=0 AND v.via<>?""",
          (hash_texto(codigo), cfg.origem, int(time.time()), agora(), cfg.via)).fetchone()
        if not p or not vigente(c, p):
            raise HTTPException(401, "Troca expirada. Volte ao perfil e tente novamente.")
        if cfg.via == "tailscale" and not permite_tailscale(p):
            raise HTTPException(403, "Use o servidor HTTPS para acessar o Clocap.")
        token = secrets.token_urlsafe(32)
        c.execute("DELETE FROM troca_conexao WHERE sessao=?", (p["sid"],))
        c.execute("UPDATE via_sessao SET via=? WHERE sessao=?", (cfg.via, p["sid"]))
        c.execute("UPDATE sessions SET token_hash=? WHERE id=?", (hash_texto(token), p["sid"]))
        preferir(c, p["id"], cfg.via)
        evento(c, p["id"], "conexão " + cfg.via)
    resposta = RedirectResponse("/#meu-perfil", status_code=303)
    gravar_cookie(resposta, cfg, token, p["manter"])
    return resposta
