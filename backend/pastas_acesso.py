from fastapi import HTTPException, WebSocketException
from starlette.requests import HTTPConnection

from . import pasta_pessoal, acesso_perfis, crm_identidade, database, planos

_CONFIGURACAO = (
    "/api/settings", "/api/shutdown", "/api/data-folder", "/api/servidor", "/api/credenciais",
    "/api/ia/chave", "/api/modelos", "/api/atualizacao", "/api/versao-combinada", "/api/aquecimento/listas",
)
_ESSENCIAL_BLOQUEADO = (
    "/api/conexoes", "/api/operacoes", "/api/permissoes",
    "/api/pessoas/importar", "/api/profiles/attachments", "/api/evomi",
)


def conferir_perfis(conexao: HTTPConnection, ids, nivel="ver"):
    pessoa = crm_identidade.pessoa_atual(conexao)
    with database.get_db() as conn:
        if acesso_perfis.e_admin(pessoa):
            ids = [pid for pid in ids if conn.execute("SELECT 1 FROM personal_profiles WHERE profile_id=?", (pid,)).fetchone()]
        permitido = all(acesso_perfis.pode_ver_perfil(conn, pessoa, pid, nivel) for pid in ids)
    if not permitido:
        if conexao.scope["type"] == "websocket":
            raise WebSocketException(1008)
        raise HTTPException(403, "Você não tem acesso a este perfil.")


def conferir_rota(conexao: HTTPConnection):
    metodo = conexao.scope.get("method")
    caminho = conexao.url.path
    entrada = caminho in {"/api/health", "/api/auth/status", "/api/auth/login"} or (
        metodo == "POST" and caminho in {
            "/api/sessao", "/api/convidados/privilegiados/aceitar", "/api/pessoas/primeiro-admin",
        }
    )
    if caminho.startswith("/api/") and not entrada and crm_identidade.exige_login():
        if crm_identidade.pessoa_atual(conexao).get("virtual"):
            if conexao.scope["type"] == "websocket":
                raise WebSocketException(1008, "Entre com sua conta.")
            raise HTTPException(401, "Entre com sua conta.")
    if caminho.startswith("/api/") and not entrada:
        plano = planos.da_conta(crm_identidade.pessoa_atual(conexao))
        if plano != "pro" and (caminho == "/api/publica" or caminho.startswith("/api/publica/")):
            raise HTTPException(403, "A API própria é exclusiva do plano Pro.")
        if plano == "essencial" and (
            (caminho == "/api/pessoas" and metodo == "GET" and conexao.query_params.get("escopo") != "amigos")
            or any(caminho == prefixo or caminho.startswith(prefixo + "/") for prefixo in _ESSENCIAL_BLOQUEADO)
            or (caminho.startswith("/api/profiles/") and any(
                trecho in caminho.split("/")[4:] for trecho in ("store-generation", "branding", "branding-images", "files", "file-folder")
            ))
        ):
            raise HTTPException(403, "Este recurso está disponível a partir do plano Plus.")
    if metodo in {"POST", "PUT", "PATCH", "DELETE"} and any(
        caminho == prefixo or caminho.startswith(prefixo + "/") for prefixo in _CONFIGURACAO
    ):
        if not acesso_perfis.e_admin(crm_identidade.pessoa_atual(conexao)):
            raise HTTPException(403, "Só Admin ou Usuário Pro pode alterar as configurações gerais.")
    pid = conexao.path_params.get("profile_id") or conexao.path_params.get("perfil_id")
    if pid:
        leitura = metodo in ("GET", "HEAD")
        rota = conexao.scope["route"].path
        operacao = rota.split("}", 1)[-1]
        if conexao.scope["type"] == "websocket" or operacao.startswith("/cdp") or operacao == "/screenshot":
            conferir_perfis(conexao, [pid], "usar")
            return
        if leitura or operacao in {
            "/agente", "/launch", "/stop", "/clipboard", "/files/{artifact_id}/open", "/aquecimento/mostrar", "/abertura/cancelar",
        }:
            conferir_perfis(conexao, [pid], "ver" if leitura else "usar")
            return
        conferir_edicao(conexao, [pid])


def conferir_edicao(conexao: HTTPConnection, ids):
    pessoa = crm_identidade.pessoa_atual(conexao)
    with database.get_db() as conn:
        if not all(acesso_perfis.pode_editar_perfil(conn, pessoa, pid) for pid in ids):
            raise HTTPException(403, "A sua conta não pode editar este perfil.")


def visiveis(conexao: HTTPConnection, perfis):
    pessoa = crm_identidade.pessoa_atual(conexao)
    with database.get_db() as conn:
        return visiveis_da_pessoa(conn, pessoa, perfis)


def visiveis_da_pessoa(conn, pessoa, perfis):
    if acesso_perfis.e_admin(pessoa):
        ocultos = {r[0] for r in conn.execute("""SELECT pp.profile_id FROM personal_profiles pp
            WHERE pp.pessoa_id<>? AND NOT EXISTS (SELECT 1 FROM profile_access a
            WHERE a.profile_id=pp.profile_id AND a.pessoa_id=?)""", (pessoa["id"], pessoa["id"]))}
        ocultos -= pasta_pessoal.recebidos(conn, pessoa["id"])
        return [p for p in perfis if p["id"] not in ocultos]
    ids = acesso_perfis.contexto(conn, pessoa)["visiveis"]
    return [p for p in perfis if p["id"] in ids]
