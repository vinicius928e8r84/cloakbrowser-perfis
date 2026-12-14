from __future__ import annotations

import time

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from . import conta_local, crm_erros, crm_identidade, database, pessoas, sessoes

router = APIRouter()
LIMITE_DE_TENTATIVAS = 5
JANELA_DE_TENTATIVAS = 300

_tentativas: dict[str, list[float]] = {}


class LoginPedido(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    senha: str = Field(min_length=1, max_length=200)
    manter_conectado: bool = False


class RedefinicaoPedido(BaseModel):
    senha_nova: str = Field(min_length=1, max_length=200)


class SenhaPedido(BaseModel):
    senha_atual: str = Field(min_length=1, max_length=200)
    senha_nova: str = Field(min_length=1, max_length=200)


class PrimeiroAdmin(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    senha: str = Field(min_length=1, max_length=200)


def limpar_tentativas() -> None:
    _tentativas.clear()


def _conferir_limite(email: str) -> None:
    agora = time.monotonic()
    recentes = [instante for instante in _tentativas.get(email, []) if agora - instante < JANELA_DE_TENTATIVAS]
    _tentativas[email] = recentes
    if len(recentes) >= LIMITE_DE_TENTATIVAS:
        raise crm_erros.MuitasTentativas("Muitas tentativas. Espere uns minutos e tente de novo.")


def _registrar_tentativa(email: str) -> None:
    _tentativas.setdefault(email, []).append(time.monotonic())


def _e_https(request: Request) -> bool:
    return "https" in (request.headers.get("x-forwarded-proto") or "")

def _entrar(response: Response, request: Request, pessoa: dict, manter_conectado: bool = False) -> dict:
    with database.get_db() as conn:
        atual = sessoes.procurar(conn, request.cookies.get(crm_identidade.cookie_sessao()))
        token = sessoes.criar(
            conn, pessoa["id"], request.headers.get("user-agent"),
            so_nesta_execucao=crm_identidade.app_nativo() and not manter_conectado,
        )
        if atual:
            sessoes.revogar(conn, atual["sessao_id"])
        pessoas.registrar_login(conn, pessoa["id"])
    response.set_cookie(
        key=crm_identidade.cookie_sessao(),
        value=token,
        httponly=True,
        samesite="strict",
        secure=_e_https(request),
        path="/",
        max_age=sessoes.DIAS_DE_VALIDADE * 24 * 3600 if manter_conectado else None,
    )
    return {"pessoa": pessoas.publica(dict(pessoa)), "modo": "sessao"}


@router.post("/api/sessao")
def entrar(pedido: LoginPedido, request: Request, response: Response):
    with crm_erros.traduzindo():
        _conferir_limite(pedido.email.strip().lower())
        with database.get_db() as conn:
            pessoa = pessoas.por_email(conn, pedido.email)
            from . import pessoas_senha

            if (
                pessoa is None
                or not pessoa["ativo"]
                or not pessoas_senha.conferir(pedido.senha, pessoa["senha_hash"])
            ):
                _registrar_tentativa(pedido.email.strip().lower())
                raise crm_erros.SemSessao("E-mail ou senha não conferem.")
            _tentativas.pop(pedido.email.strip().lower(), None)
            return _entrar(response, request, pessoa, pedido.manter_conectado)


@router.get("/api/sessao")
def quem_sou_eu(request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    from . import main as servidor

    resposta = {
        "modo": crm_identidade.modo_atual(request),
        "pessoa": pessoa,
        "auth_required": servidor.AUTH_TOKEN is not None,
        "pode_unificar_local": pessoa.get("virtual", False) and conta_local.disponivel(request),
    }
    if pessoa.get("virtual"):
        resposta["pessoa"] = {
            chave: pessoa[chave]
            for chave in ("id", "nome", "email", "papel", "virtual")
        }
    else:
        resposta["pessoa"] = pessoas.publica(dict(pessoa))
    return resposta


@router.delete("/api/sessao")
def sair(request: Request, response: Response):
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get("sessao_id"):
        with database.get_db() as conn:
            sessoes.revogar(conn, pessoa["sessao_id"])
    response.delete_cookie(crm_identidade.cookie_sessao(), path="/", secure=_e_https(request), samesite="strict")
    return {"ok": True}


@router.post("/api/sessao/redefinir-senha")
def redefinir_senha(pedido: RedefinicaoPedido, request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    with crm_erros.traduzindo():
        if pessoa.get("virtual") or not pessoa.get("sessao_id"):
            raise crm_erros.SemSessao("Entre com sua conta para redefinir a senha.")
        with database.get_db() as conn:
            pessoas.redefinir_senha_da_sessao(conn, pessoa["id"], pedido.senha_nova, pessoa["sessao_id"])
    return {"ok": True}


@router.post("/api/sessao/senha")
def trocar_senha(pedido: SenhaPedido, request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    with crm_erros.traduzindo():
        if pessoa.get("virtual"):
            raise crm_erros.SemSessao("Entre com a sua conta para trocar a senha.")
        with database.get_db() as conn:
            pessoas.trocar_senha(
                conn, pessoa["id"], pedido.senha_atual, pedido.senha_nova, pessoa.get("sessao_id")
            )
    return {"ok": True}


@router.get("/api/sessao/aparelhos")
def aparelhos(request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    with crm_erros.traduzindo():
        if pessoa.get("virtual"):
            raise crm_erros.SemSessao("Entre com a sua conta para ver os aparelhos.")
        with database.get_db() as conn:
            itens = sessoes.listar(conn, pessoa["id"])
    for item in itens:
        item["atual"] = item["id"] == pessoa.get("sessao_id")
    return {"itens": itens}


@router.delete("/api/sessao/aparelhos/{sessao_id}")
def encerrar_aparelho(sessao_id: str, request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    with crm_erros.traduzindo():
        if pessoa.get("virtual"):
            raise crm_erros.SemSessao("Entre com a sua conta para encerrar aparelhos.")
        with database.get_db() as conn:
            donas = [item["id"] for item in sessoes.listar(conn, pessoa["id"])]
            if sessao_id not in donas:
                raise crm_erros.NaoEncontrado("Sessão não encontrada.")
            sessoes.revogar(conn, sessao_id)
    return {"ok": True}


@router.post("/api/pessoas/primeiro-admin", status_code=201)
def primeiro_admin(pedido: PrimeiroAdmin, request: Request, response: Response):
    with crm_erros.traduzindo():
        unificar_local = conta_local.disponivel(request)
        if unificar_local and request.headers.get("origin") != str(request.base_url).rstrip("/"):
            raise crm_erros.Proibido("Abra o Clocap neste computador para criar a conta local.")
        with database.get_db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if pessoas.contar(conn) > 0:
                raise crm_erros.Conflito(
                    "Já existe conta cadastrada. Peça a um administrador para criar a sua."
                )
            pessoa = pessoas.criar(conn, pedido.nome, pedido.email, "fundador", pedido.senha, confirmar=False)
            if unificar_local:
                conta_local.vincular(conn, pessoa["id"])
        return _entrar(response, request, pessoa)


@router.post("/api/sessao/limpar-vencidas")
def limpar_vencidas(request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get("papel") not in ("fundador", "admin"):
        raise crm_erros.Proibido("Só um administrador pode limpar sessões.")
    with database.get_db() as conn:
        sessoes.limpar_vencidas(conn)
    return {"ok": True}
