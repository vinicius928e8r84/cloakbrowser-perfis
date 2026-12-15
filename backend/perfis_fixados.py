from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StrictBool

from . import crm_identidade, database
from .cloud_acoes import Conta
from .cloud_perfis import Perfil, perfil_visivel

router = APIRouter()


class Preferencia(BaseModel):
    fixado: StrictBool


def da_pessoa(pessoa):
    with database.get_db() as conn:
        return {r[0]: bool(r[1]) for r in conn.execute("SELECT perfil_id,fixado FROM perfil_fixado WHERE pessoa_id=?", (pessoa["id"],))}


def gravar(pid, pessoa, pedido):
    with database.get_db() as conn, conn:
        conn.execute("""INSERT INTO perfil_fixado VALUES (?,?,?) ON CONFLICT (pessoa_id,perfil_id)
            DO UPDATE SET fixado=excluded.fixado""", (pessoa["id"], pid, pedido.fixado))
    return pedido


@router.get("/cloud-api/v1/perfis/{id}/fixado")
def ler(perfil: Perfil, pessoa: Conta):
    return {"fixado": da_pessoa(pessoa).get(perfil["id"], False)}


@router.put("/cloud-api/v1/perfis/{id}/fixado")
def salvar(perfil: Perfil, pessoa: Conta, pedido: Preferencia):
    return gravar(perfil["id"], pessoa, pedido)


@router.put("/api/fixados/{id}")
def pelo_painel(id: str, request: Request, pedido: Preferencia):
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get("virtual"):
        raise HTTPException(401, "Entre com sua conta.")
    perfil_visivel(id, pessoa)
    return gravar(id, pessoa, pedido)
