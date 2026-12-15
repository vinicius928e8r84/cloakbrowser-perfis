import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import crm_identidade, database, pastas_acesso, planos

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/api/publica/token", status_code=201)
def gerar_token(request: Request, response: Response):
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get("virtual"):
        raise HTTPException(401, "Entre com sua conta para gerar um token.")
    if pessoa["deve_trocar_senha"] or planos.da_conta(pessoa) != "pro":
        raise HTTPException(403, "É necessária uma conta Pro com senha definida.")
    token = "v4." + secrets.token_urlsafe(32)
    with database.get_db() as conn, conn:
        conn.execute("""
            INSERT INTO cloud_api_tokens (pessoa_id, token_hash) VALUES (?, ?)
            ON CONFLICT(pessoa_id) DO UPDATE SET token_hash = excluded.token_hash
        """, (pessoa["id"], _hash(token)))
    response.headers["Cache-Control"] = "no-store"
    return {"token": token}


def conta_do_token(response: Response, credencial: HTTPAuthorizationCredentials | None = Depends(bearer)):
    with database.get_db() as conn:
        pessoa = credencial and conn.execute("""
            SELECT p.id, p.papel FROM people p JOIN cloud_api_tokens t ON p.id = t.pessoa_id
            WHERE t.token_hash = ? AND p.ativo = 1 AND p.deve_trocar_senha = 0
        """, (_hash(credencial.credentials),)).fetchone()
        if not pessoa:
            raise HTTPException(401, "Token ausente ou inválido.", headers={"WWW-Authenticate": "Bearer"})
        pessoa = dict(pessoa)
        if planos.da_conta(pessoa) != "pro":
            raise HTTPException(403, "A Cloud API exige uma conta Pro.")
    response.headers["Cache-Control"] = "no-store"
    return pessoa


def conta_de_perfis(pessoa: dict = Depends(conta_do_token), credencial: HTTPAuthorizationCredentials = Depends(bearer)):
    if not credencial.credentials.startswith(("v2.", "v3.", "v4.")):
        raise HTTPException(403, "Gere um novo token em Configurações para acessar esta operação.")
    return pessoa


def conta_de_grupos(pessoa: dict = Depends(conta_do_token), credencial: HTTPAuthorizationCredentials = Depends(bearer)):
    if not credencial.credentials.startswith(("v3.", "v4.")):
        raise HTTPException(403, "Gere um novo token para gerenciar grupos e compartilhamentos.")
    return pessoa


def conta_de_acoes(pessoa: dict = Depends(conta_do_token), credencial: HTTPAuthorizationCredentials = Depends(bearer)):
    if not credencial.credentials.startswith("v4."):
        raise HTTPException(403, "Gere um novo token para usar as ações de Perfis.")
    return pessoa


@router.get("/cloud-api/v1/perfis")
def listar_perfis(pessoa: dict = Depends(conta_do_token)):
    with database.get_db() as conn:
        perfis = conn.execute("SELECT id, name FROM profiles WHERE archived_at IS NULL ORDER BY name, id")
        return [dict(p) for p in pastas_acesso.visiveis_da_pessoa(conn, pessoa, perfis)]
