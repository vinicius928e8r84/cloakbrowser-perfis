import json
import time
from typing import Annotated

from fastapi import APIRouter, Body, Header, HTTPException, Response
from pydantic import Field

from .. import planos
from .banco import agora, evento, identificador, limites
from .contas import Conta, Entrada
from . import grupos

router = APIRouter()
PRAZO = 150
PACOTE_MAX = 32 * 1024**2
COTA = 2 * 1024**3
ACESSO = """SELECT f.*, g.nome AS equipe, m.nivel, f.dono=? AS meu FROM fichas f
 LEFT JOIN grupos g ON f.grupo=g.id LEFT JOIN membros m ON m.grupo=f.grupo AND m.pessoa=?
 JOIN people d ON d.id=f.dono LEFT JOIN assinaturas s ON s.pessoa=d.id
 WHERE (f.dono=? OR (m.pessoa IS NOT NULL AND d.ativo=1 AND d.papel IN ('fundador','admin','plus')
 AND (s.ate IS NULL OR s.ate>=date('now'))))"""


class Dados(Entrada):
    nome: str = Field(min_length=1, max_length=120, pattern=r"\S")
    notas: str = Field(default="", max_length=8000)
    tags: str = Field(default="", max_length=240)
    grupo: str | None = Field(default=None, min_length=1, max_length=64)


class Reserva(Entrada):
    reserva: str = Field(min_length=1, max_length=64)
    base: int = Field(ge=1)


class Salvar(Reserva):
    dados: Dados


def ficha(a, pid, editar=False):
    f = a.c.execute(ACESSO + " AND f.id=?", (a.id, a.id, a.id, pid)).fetchone()
    if not f:
        raise HTTPException(404, "Perfil indisponível.")
    if editar and not f["meu"] and f["nivel"] != "editar":
        raise HTTPException(403, "Seu acesso permite apenas leitura.")
    return f


def versao(a, f, n=None):
    v = a.c.execute("""SELECT v.*,coalesce(length(p.dados)-28,0) AS tamanho FROM versoes v
        LEFT JOIN pacotes p ON p.id=v.pacote WHERE v.ficha=? AND v.numero=?""",
                    (f["id"], f["atual"] if n is None else n)).fetchone()
    if not v:
        raise HTTPException(404, "Versão indisponível.")
    return v


def dados(a, v):
    return json.loads(a.db.decifrar(v["dados"], f'{v["ficha"]}/{v["numero"]}'))


def ocupado(f):
    return bool(f["vence"] and f["vence"] > time.time())


def item(a, f):
    v = versao(a, f)
    return {**dados(a, v), "id": f["id"], "equipe": f["equipe"], "grupo": f["grupo"], "meu": bool(f["meu"]),
            "editar": bool(f["meu"] or f["nivel"] == "editar"), "ocupado": ocupado(f),
            "atual": f["atual"], "quando": v["quando"], "tamanho": v["tamanho"]}


def uso(a, dono):
    return a.c.execute("""SELECT coalesce(sum(tamanho),0) FROM (
        SELECT length(v.dados) AS tamanho FROM versoes v JOIN fichas f ON v.ficha=f.id WHERE f.dono=?
        UNION ALL SELECT length(p.dados) AS tamanho FROM pacotes p JOIN fichas f ON p.ficha=f.id WHERE f.dono=?)""",
                       (dono, dono)).fetchone()[0]


@router.get("/painel")
def painel(a: Conta):
    fichas = [item(a, f) for f in a.c.execute(ACESSO, (a.id,)*3)]
    fichas.sort(key=lambda x: x["quando"], reverse=True)
    return {"perfis": fichas, "grupos": grupos.listar(a), "uso": uso(a, a.id), "cota": COTA,
            "agora": agora(), "plano": limites(a.pessoa)}


def publicar(a, f, d, pacote=None, acao="salvar"):
    pid, n = f["id"], f["atual"] + 1
    if d.grupo != f["grupo"]:
        if not f["meu"]:
            raise HTTPException(403, "Somente o titular pode mover o perfil.")
        if d.grupo:
            grupos.gerencia(a, d.grupo)
    conteudo = json.dumps({"nome": d.nome.strip(), "notas": d.notas, "tags": d.tags}, ensure_ascii=False).encode()
    valor = a.db.cifrar(conteudo, f"{pid}/{n}")
    if uso(a, f["dono"]) + len(valor) > COTA:
        raise HTTPException(409, "Espaço esgotado. Nenhum dado foi substituído.")
    a.c.execute("INSERT INTO versoes VALUES (?,?,?,?,?,?)", (pid, n, a.id, agora(), valor, pacote))
    a.c.execute("""UPDATE fichas SET atual=?,grupo=?,sessao=NULL,reserva=NULL,vence=NULL WHERE id=?""",
                (n, d.grupo, pid))
    evento(a.c, a.id, acao, pid)
    return item(a, ficha(a, pid))


@router.post("/perfis", status_code=201)
def criar(d: Dados, a: Conta):
    total = a.c.execute("SELECT count(*) FROM fichas WHERE dono=?", (a.id,)).fetchone()[0]
    planos.conferir_cota(limites(a.pessoa)["nome"], "perfis", total)
    pid = identificador()
    a.c.execute("INSERT INTO fichas(id,dono) VALUES (?,?)", (pid, a.id))
    return publicar(a, ficha(a, pid), d, acao="criar")


def validar(a, pid, r):
    f = ficha(a, pid, True)
    if (not ocupado(f) or f["sessao"] != a.sessao or r.reserva != f["reserva"] or f["atual"] != r.base):
        raise HTTPException(409, "A reserva ou a versão mudou. Reabra o perfil antes de salvar.")
    return f


@router.post("/perfis/{pid}/abrir")
def abrir(pid: str, a: Conta):
    f = ficha(a, pid, True)
    if ocupado(f):
        raise HTTPException(409, "Em uso em outra janela. Aguarde a liberação.")
    chave = identificador()
    a.c.execute("UPDATE fichas SET sessao=?,reserva=?,vence=? WHERE id=?",
                (a.sessao, chave, int(time.time()) + PRAZO, pid))
    return {"dados": item(a, f), "reserva": chave, "base": f["atual"]}


@router.post("/perfis/{pid}/renovar")
def renovar(pid: str, r: Reserva, a: Conta):
    validar(a, pid, r)
    a.c.execute("UPDATE fichas SET vence=? WHERE id=?", (int(time.time()) + PRAZO, pid))
    return {"ok": True}


@router.post("/perfis/{pid}/liberar")
def liberar(pid: str, r: Reserva, a: Conta):
    validar(a, pid, r)
    a.c.execute("UPDATE fichas SET sessao=NULL,reserva=NULL,vence=NULL WHERE id=?", (pid,))
    return {"ok": True}


@router.put("/perfis/{pid}")
def salvar(pid: str, r: Salvar, a: Conta):
    f = validar(a, pid, r)
    return publicar(a, f, r.dados, versao(a, f)["pacote"])


@router.get("/perfis/{pid}/versoes")
def historico(pid: str, a: Conta):
    f = ficha(a, pid)
    linhas = a.c.execute("""SELECT v.numero,v.quando,v.pacote IS NOT NULL AS arquivo,p.nome AS autor
        FROM versoes v JOIN people p ON p.id=v.autor WHERE ficha=? ORDER BY numero DESC""", (pid,))
    return [dict(x) for x in linhas if f["meu"] or x["numero"] == f["atual"]]


@router.post("/perfis/{pid}/versoes/{n}/restaurar")
def restaurar(pid: str, n: int, r: Reserva, a: Conta):
    f = validar(a, pid, r)
    if not f["meu"]:
        raise HTTPException(403, "Somente o titular pode recuperar versões anteriores.")
    v = versao(a, f, n)
    return publicar(a, f, Dados(**dados(a, v), grupo=f["grupo"]), v["pacote"], "restaurar")


@router.put("/perfis/{pid}/pacote")
def anexar(pid: str, base: int, reserva: Annotated[str, Header(min_length=1, max_length=64)], a: Conta,
           valor: Annotated[bytes, Body(media_type="application/octet-stream")]):
    if base < 1:
        raise HTTPException(422, "Versão inválida.")
    f = validar(a, pid, Reserva(reserva=reserva, base=base))
    if not valor or len(valor) > PACOTE_MAX:
        raise HTTPException(413, "Envie um pacote de até 32 MiB.")
    pacote = identificador()
    a.c.execute("INSERT INTO pacotes VALUES (?,?,?)", (pacote, pid, a.db.cifrar(valor, pacote)))
    return publicar(a, f, Dados(**dados(a, versao(a, f)), grupo=f["grupo"]), pacote, "enviar pacote")


@router.get("/perfis/{pid}/pacote")
def baixar(pid: str, a: Conta, n: int | None = None):
    f = ficha(a, pid)
    if not f["meu"] and n is not None and n != f["atual"]:
        raise HTTPException(403, "Somente o titular pode baixar versões anteriores.")
    v = versao(a, f, n)
    linha = a.c.execute("SELECT dados FROM pacotes WHERE id=? AND ficha=?", (v["pacote"], pid)).fetchone()
    if not linha:
        raise HTTPException(404, "Esta versão não tem pacote.")
    return Response(a.db.decifrar(linha[0], v["pacote"]), media_type="application/octet-stream",
                    headers={"Content-Disposition": 'attachment; filename="perfil.clocap"'})
