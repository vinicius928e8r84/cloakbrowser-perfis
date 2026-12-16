from pathlib import Path
import shutil
import time

from fastapi import APIRouter, HTTPException

from .banco import agora, evento
from .contas import Conta, Plano, encerrar

router = APIRouter()


@router.get("/administracao")
def painel(a: Conta):
    disco = shutil.disk_usage(a.db.pasta)
    copias = list((Path(a.db.pasta) / "copias").glob("*.clobak"))
    contas = [dict(x) for x in a.c.execute("""SELECT p.id,p.nome,p.papel,p.ativo,s.ate
        FROM people p LEFT JOIN assinaturas s ON p.id=s.pessoa ORDER BY p.nome""")]
    return {"contas": contas, "perfis": a.c.execute("SELECT count(*) FROM fichas").fetchone()[0],
            "reservas": a.c.execute("SELECT count(*) FROM fichas WHERE vence>?", (time.time(),)).fetchone()[0],
            "sessoes": a.c.execute("SELECT count(*) FROM sessions WHERE revogada_em IS NULL AND expira_em>?",
                                  (agora(),)).fetchone()[0],
            "disco": disco.total, "livre": disco.free,
            "backup": max((p.stat().st_mtime for p in copias), default=None),
            "eventos": [dict(x) for x in a.c.execute("""SELECT e.data,p.nome,e.acao FROM eventos e
                         LEFT JOIN people p ON p.id=e.pessoa ORDER BY e.rowid DESC LIMIT 20""")]}


@router.put("/administracao/contas/{pid}")
def definir(pid: str, body: Plano, a: Conta):
    alterado = a.c.execute("""UPDATE people SET ativo=?,papel=?,atualizado_em=?
        WHERE id=? AND papel IN ('admin','plus','essencial')""",
                           (body.ativo, "admin" if body.plano == "pro" else body.plano, agora(), pid))
    if not alterado.rowcount:
        raise HTTPException(404, "Conta de cliente indisponível.")
    a.c.execute("""INSERT INTO assinaturas VALUES (?,?) ON CONFLICT(pessoa)
        DO UPDATE SET ate=excluded.ate""", (pid, body.ate.isoformat() if body.ate else None))
    for linha in a.c.execute("SELECT id FROM sessions WHERE pessoa_id=? AND revogada_em IS NULL", (pid,)).fetchall():
        encerrar(a.c, linha["id"])
    evento(a.c, a.id, "alterar assinatura", pid)
    return {"ok": True}
