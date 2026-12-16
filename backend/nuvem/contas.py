from dataclasses import dataclass
from datetime import date
import hashlib
import sqlite3
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import pessoas, pessoas_senha, sessoes
from .banco import Banco, agora, evento, limites


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Entrada):
    email: str = Field(min_length=3, max_length=254)
    senha: str = Field(min_length=1, max_length=200)
    manter: bool = False
    aparelho: str = Field(min_length=1, max_length=64)


class Limitador:
    def __init__(self):
        self.ficticio = pessoas_senha.gerar_hash_aleatorio()

    def conferir(self, c, ip, email):
        alvo = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        t = int(time.time())
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM tentativas WHERE instante<?", (t-300,))
        for chave, limite in ((alvo, 10), (ip, 60)):
            if c.execute("SELECT count(*) FROM tentativas WHERE chave=?", (chave,)).fetchone()[0] >= limite:
                raise HTTPException(429, "Espere alguns minutos antes de tentar novamente.")
            c.execute("INSERT INTO tentativas VALUES (?,?)", (chave,t))
        c.commit()


def vencimento(c, pid):
    linha = c.execute("SELECT ate FROM assinaturas WHERE pessoa=?", (pid,)).fetchone()
    return linha[0] if linha else None


def vigente(c, p):
    ate = vencimento(c, p["id"])
    return p["ativo"] and not p["deve_trocar_senha"] and (not ate or ate >= agora()[:10])


def resumo(c, p, privado):
    return {"nome": p["nome"], "papel": p["papel"], "plano": limites(p),
            "ate": vencimento(c, p["id"]), "privado": privado}


@dataclass
class Acesso:
    db: Banco
    c: sqlite3.Connection
    pessoa: dict
    privado: bool

    @property
    def id(self):
        return self.pessoa["id"]

    @property
    def sessao(self):
        return self.pessoa["sessao_id"]


def autenticado(request: Request):
    cfg = request.app.state
    with cfg.db.abrir() as c:
        token = request.cookies.get(cfg.cookie)
        if not sessoes.procurar(c, token):
            raise HTTPException(401, "Entre novamente.")
        c.execute("BEGIN IMMEDIATE" if request.method != "GET" else "BEGIN")
        p = sessoes.procurar(c, token)
        if not p or not vigente(c, p) or not c.execute(
            "SELECT 1 FROM dispositivos WHERE sessao=? AND privado=?", (p["sessao_id"], cfg.privado)
        ).fetchone() or (cfg.privado and p["papel"] != "fundador"):
            raise HTTPException(401, "Sessão encerrada ou plano vencido.")
        yield Acesso(cfg.db, c, p, cfg.privado)


Conta = Annotated[Acesso, Depends(autenticado, scope="function")]
router = APIRouter()


def encerrar(c, sid):
    c.execute("UPDATE fichas SET sessao=NULL, reserva=NULL, vence=NULL WHERE sessao=?", (sid,))
    c.execute("UPDATE sessions SET revogada_em=? WHERE id=? AND revogada_em IS NULL", (agora(), sid))


@router.post("/sessao")
def entrar(body: Login, request: Request, response: Response):
    cfg = request.app.state
    with cfg.db.abrir() as c:
        cfg.limite.conferir(c, request.client.host if request.client else "", body.email)
        p = pessoas.por_email(c, body.email)
        valido = pessoas_senha.conferir(body.senha, p["senha_hash"] if p else cfg.limite.ficticio)
        if not valido or not p or not vigente(c, p) or (cfg.privado and p["papel"] != "fundador"):
            raise HTTPException(401, "Confira seus dados e a validade do acesso.")
        anterior = sessoes.procurar(c, request.cookies.get(cfg.cookie))
        if anterior:
            encerrar(c, anterior["sessao_id"])
        token = sessoes.criar(c, p["id"], body.aparelho)
        sid = sessoes.procurar(c, token)["sessao_id"]
        c.execute("INSERT INTO dispositivos VALUES (?,?)", (sid, cfg.privado))
        evento(c, p["id"], "entrada privada" if cfg.privado else "entrada")
        response.set_cookie(cfg.cookie, token, httponly=True, secure=cfg.https, samesite="strict",
                            max_age=sessoes.DIAS_DE_VALIDADE * 86400 if body.manter else None)
        return resumo(c, p, cfg.privado)


@router.get("/sessao")
def quem(a: Conta):
    return resumo(a.c, a.pessoa, a.privado)


@router.delete("/sessao")
def sair(a: Conta, request: Request, response: Response):
    encerrar(a.c, a.sessao)
    response.delete_cookie(request.app.state.cookie, secure=request.app.state.https, httponly=True, samesite="strict")
    return {"ok": True}


@router.get("/dispositivos")
def dispositivos(a: Conta):
    return [dict(s, atual=s["id"] == a.sessao) for s in sessoes.listar(a.c, a.id) if s["expira_em"] > agora()]


@router.delete("/dispositivos/{sid}")
def desconectar(sid: str, a: Conta):
    if sid == a.sessao or not a.c.execute(
        "SELECT 1 FROM sessions WHERE id=? AND pessoa_id=?", (sid, a.id)
    ).fetchone():
        raise HTTPException(404, "Dispositivo indisponível.")
    encerrar(a.c, sid)
    evento(a.c, a.id, "revogação")
    return {"ok": True}


class Plano(Entrada):
    plano: Literal["pro", "plus", "essencial"]
    ate: date | None
    ativo: bool
