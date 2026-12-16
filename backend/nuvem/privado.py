from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .banco import agora, evento
from .contas import encerrar


class Plano(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plano: Literal["pro", "plus", "essencial"]
    ate: date | None
    ativo: bool


def definir(db, pid, pedido: Plano):
    with db.abrir() as c:
        c.execute("BEGIN IMMEDIATE")
        alterado = c.execute("""UPDATE people SET ativo=?,papel=?,atualizado_em=?
            WHERE id=? AND papel IN ('admin','plus','essencial')""",
            (pedido.ativo, "admin" if pedido.plano == "pro" else pedido.plano, agora(), pid))
        if not alterado.rowcount:
            raise ValueError("Conta de cliente indisponível.")
        c.execute("""INSERT INTO assinaturas VALUES (?,?) ON CONFLICT(pessoa)
            DO UPDATE SET ate=excluded.ate""", (pid, pedido.ate.isoformat() if pedido.ate else None))
        for linha in c.execute("SELECT id FROM sessions WHERE pessoa_id=? AND revogada_em IS NULL", (pid,)).fetchall():
            encerrar(c, linha["id"])
        evento(c, None, "manutenção de assinatura", pid)
