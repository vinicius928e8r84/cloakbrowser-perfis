from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import crm_identidade, crm_erros, database, pessoas

router = APIRouter(prefix="/api/amigos")


class Pedido(BaseModel):
    apelido: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=1, max_length=254)


class Resposta(BaseModel):
    aceitar: bool


def listar(conn, usuario):
    linhas = conn.execute("""
        SELECT a.id, p.email, CASE WHEN a.remetente = :id THEN a.apelido ELSE p.nome END AS nome,
               CASE WHEN a.aceita THEN 'amigos' WHEN a.remetente = :id THEN 'enviadas'
                    ELSE 'recebidas' END AS grupo
        FROM amizades a JOIN people p
          ON p.id = CASE WHEN a.remetente = :id THEN a.destinatario ELSE a.remetente END
        WHERE a.remetente = :id OR a.destinatario = :id
        ORDER BY nome COLLATE NOCASE, email
    """, {"id": usuario})
    resultado = {"amigos": [], "enviadas": [], "recebidas": [], "autenticado": True}
    for linha in linhas:
        resultado[linha["grupo"]].append({campo: linha[campo] for campo in ("id", "nome", "email")})
    return resultado


def ids_aceitos(conn, usuario):
    return {r[0] for r in conn.execute("""
        SELECT p.id FROM amizades a JOIN people p
          ON p.id = CASE WHEN a.remetente = :id THEN a.destinatario ELSE a.remetente END
        WHERE a.aceita = 1 AND p.ativo = 1 AND :id IN (a.remetente, a.destinatario)
    """, {"id": usuario})}


def exigir_amizade(conn, ator, alvo_id, *, permite_proprio=False):
    if not ator.get("virtual") and (
        (permite_proprio and ator["id"] == alvo_id) or alvo_id in ids_aceitos(conn, ator["id"])
    ):
        return
    raise crm_erros.Proibido("Adicione a pessoa em Configurações → Amigos e aguarde a aceitação.")


def conta(pessoa):
    if pessoa.get("virtual"):
        raise HTTPException(401, "Entre com sua conta para gerenciar amizades.")
    return pessoa["id"]


@router.get("")
def amigos(pessoa=Depends(crm_identidade.pessoa_atual)):
    if pessoa.get("virtual"):
        return {"autenticado": False, "amigos": [], "enviadas": [], "recebidas": []}
    with database.get_db() as conn:
        return listar(conn, conta(pessoa))


@router.post("", status_code=201)
def solicitar(pedido: Pedido, pessoa=Depends(crm_identidade.pessoa_atual)):
    origem = conta(pessoa)
    apelido = pedido.apelido.strip()
    if not apelido:
        raise HTTPException(422, "Informe o apelido do amigo.")
    with database.get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        alvo = pessoas.por_email(conn, pedido.email)
        if not alvo or not alvo["ativo"]:
            raise HTTPException(404, "Nenhuma conta ativa cadastrada com esse e-mail.")
        if origem == alvo["id"]:
            raise HTTPException(422, "Informe o e-mail de outra pessoa.")
        salvo = conn.execute("""INSERT INTO amizades (id, remetente, destinatario, apelido)
                                VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                             (str(uuid4()), origem, alvo["id"], apelido))
        if not salvo.rowcount:
            raise HTTPException(409, "Já existe uma amizade ou solicitação entre vocês.")
        conn.commit()
        return listar(conn, origem)


@router.put("/{pedido_id}")
def responder(pedido_id: str, resposta: Resposta, pessoa=Depends(crm_identidade.pessoa_atual)):
    usuario = conta(pessoa)
    with database.get_db() as conn:
        comando = "UPDATE amizades SET aceita = 1" if resposta.aceitar else "DELETE FROM amizades"
        alterado = conn.execute(comando + " WHERE id = ? AND destinatario = ? AND aceita = 0",
                                (pedido_id, usuario))
        if not alterado.rowcount:
            raise HTTPException(404, "Solicitação pendente não encontrada.")
        conn.commit()
        return listar(conn, usuario)
