from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import Field

from .. import pessoas, planos
from .banco import evento, identificador, limites
from .contas import Conta, Entrada, vigente

router = APIRouter()


class Grupo(Entrada):
    nome: str = Field(min_length=1, max_length=72, pattern=r"\S")


class Membro(Entrada):
    email: str = Field(max_length=254)
    nivel: Literal["ver", "editar"]


def gerencia(a, gid=None):
    if limites(a.pessoa)["nome"] == "essencial":
        raise HTTPException(403, "Grupos estão disponíveis nos planos Plus e Pro.")
    if gid and not a.c.execute("SELECT 1 FROM grupos WHERE id=? AND dono=?", (gid, a.id)).fetchone():
        raise HTTPException(404, "Grupo indisponível.")


def listar(a):
    itens = []
    for g in a.c.execute("""SELECT g.id,g.nome,g.dono=? AS meu,m.nivel FROM grupos g LEFT JOIN membros m
        ON g.id=m.grupo AND m.pessoa=? WHERE g.dono=? OR m.pessoa=? ORDER BY g.nome""", (a.id,)*4):
        membros = []
        if g["meu"]:
            membros = [dict(m) for m in a.c.execute("""SELECT p.id,p.nome,m.nivel FROM membros m
              JOIN people p ON p.id=m.pessoa WHERE m.grupo=? ORDER BY p.nome""", (g["id"],))]
        itens.append(dict(g, membros=membros))
    return itens


@router.post("/grupos", status_code=201)
def criar(body: Grupo, a: Conta):
    gerencia(a)
    gid = identificador()
    cursor = a.c.execute("INSERT OR IGNORE INTO grupos VALUES (?,?,?)", (gid, a.id, body.nome.strip()))
    if not cursor.rowcount:
        raise HTTPException(409, "Você já tem um grupo com esse nome.")
    evento(a.c, a.id, "criar grupo", gid)
    return {"id": gid}


def liberar(c, grupo, pessoa):
    c.execute("""UPDATE fichas SET sessao=NULL,reserva=NULL,vence=NULL WHERE grupo=?
        AND sessao IN (SELECT id FROM sessions WHERE pessoa_id=?)""", (grupo, pessoa))


@router.put("/grupos/{gid}/membros")
def incluir(gid: str, body: Membro, a: Conta):
    gerencia(a, gid)
    p = pessoas.por_email(a.c, body.email)
    if not p or p["id"] == a.id or not vigente(a.c, p):
        raise HTTPException(422, "Informe outra conta ativa do Clocap.")
    ids = {m[0] for m in a.c.execute("""SELECT DISTINCT pessoa FROM membros m JOIN grupos g ON
          g.id=m.grupo WHERE g.dono=?""", (a.id,))}
    if p["id"] not in ids:
        planos.conferir_cota(limites(a.pessoa)["nome"], "pessoas", 1 + len(ids))
    a.c.execute("""INSERT INTO membros VALUES (?,?,?) ON CONFLICT(grupo,pessoa)
        DO UPDATE SET nivel=excluded.nivel""", (gid, p["id"], body.nivel))
    if body.nivel == "ver":
        liberar(a.c, gid, p["id"])
    evento(a.c, a.id, "acesso " + body.nivel, gid)
    return {"ok": True}


@router.delete("/grupos/{gid}/membros/{pid}")
def remover(gid: str, pid: str, a: Conta):
    if not a.c.execute("SELECT 1 FROM grupos WHERE id=? AND dono=?", (gid, a.id)).fetchone():
        raise HTTPException(404, "Grupo indisponível.")
    a.c.execute("DELETE FROM membros WHERE grupo=? AND pessoa=?", (gid, pid))
    liberar(a.c, gid, pid)
    evento(a.c, a.id, "remover acesso", gid)
    return {"ok": True}
