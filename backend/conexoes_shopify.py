from contextlib import contextmanager
from hashlib import sha256
from sqlite3 import IntegrityError
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints

from . import chaveiro, crm_erros, crm_identidade, database, pastas_acesso, planos
from .informacoes_usuario_routes import ShopifyApp, carregar, gravar
from .loja_infoprodutos import ErroLoja
from .loja_shopify import DOMINIO, VERSAO, LojaShopify
from .origem_local import NOMES_LOCAIS
from .profile_file_helpers import _require_profile

router = APIRouter(prefix="/api/conexoes/shopify")
Formato = Literal["vitrine", "checkout"]


class CadastroPerfil(BaseModel):
    formato: Formato | None = None


class CadastroManual(ShopifyApp):
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    formato: Formato


@contextmanager
def banco():
    with database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""CREATE TABLE IF NOT EXISTS conexoes_shopify (
            pessoa TEXT NOT NULL, dominio TEXT NOT NULL, formato TEXT NOT NULL,
            nome TEXT, perfil TEXT REFERENCES profiles(id) ON DELETE CASCADE,
            PRIMARY KEY (pessoa, dominio), UNIQUE (pessoa, perfil))""")
        if "nome" not in {r["name"] for r in conn.execute("PRAGMA table_info(conexoes_shopify)")}:
            conn.execute("ALTER TABLE conexoes_shopify ADD COLUMN nome TEXT")
        conn.execute("""CREATE TABLE IF NOT EXISTS perfis_shopify_desvinculados (
            pessoa TEXT NOT NULL, perfil TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            pendente INTEGER NOT NULL, PRIMARY KEY(pessoa, perfil))""")
        yield conn


def titular(request: Request):
    if not request.client or request.client.host not in NOMES_LOCAIS or request.url.hostname not in NOMES_LOCAIS:
        raise HTTPException(403, "Abra o painel local para acessar as conexões.")
    return crm_identidade.pessoa_atual(request)["id"]


@router.get("")
def listar(request: Request, incluir_desvinculados: bool = False):
    pessoa = titular(request)
    visiveis = {p["id"] for p in pastas_acesso.visiveis(request, database.list_profiles()) if not p["archived_at"]}
    with banco() as conn:
        linhas = conn.execute("SELECT nome, dominio, formato, perfil, ? AS versao FROM conexoes_shopify WHERE pessoa=? ORDER BY dominio", (VERSAO, pessoa,))
        cadastros = [dict(r) for r in linhas if not r["perfil"] or r["perfil"] in visiveis]
        if not incluir_desvinculados:
            return cadastros
        ocultos = conn.execute("SELECT perfil FROM perfis_shopify_desvinculados WHERE pessoa=?", (pessoa,))
        return {"cadastros": cadastros, "desvinculados": [r["perfil"] for r in ocultos if r["perfil"] in visiveis]}


def dominio_valido(app):
    dominio = app.domain.strip().lower().removeprefix("https://").rstrip("/")
    if not DOMINIO.fullmatch(dominio) or not app.client_id.strip() or not app.client_secret.strip():
        raise HTTPException(422, "Informe o domínio .myshopify.com, o Client ID e o Client Secret.")
    return dominio


def validar_loja(app, dominio, perfil=None):
    try:
        with httpx.Client(timeout=15) as cliente:
            loja = LojaShopify(cliente, app)
            dados = loja.consulta("{shop{myshopifyDomain}}", "shop")
            if not isinstance(dados, dict) or dados.get("myshopifyDomain") != dominio:
                raise ErroLoja("A Shopify não confirmou o domínio da loja.")
    except ErroLoja as erro:
        raise HTTPException(422, str(erro).replace("app Online Store", "app Redirect" if perfil else "app Shopify")) from None


def conferir_cota(conn, pessoa, plano):
    if planos.LIMITES[plano]["conexoes"] is not None:
        total = conn.execute("SELECT count(*) FROM conexoes_shopify WHERE pessoa=?", (pessoa,)).fetchone()[0]
        planos.conferir_cota(plano, "conexoes", total)


def registrar(pessoa, app, formato, perfil=None, nome=None, plano="pro"):
    dominio = dominio_valido(app)
    if planos.LIMITES[plano]["conexoes"] is not None:
        with banco() as conn, crm_erros.traduzindo():
            conferir_cota(conn, pessoa, plano)
    validar_loja(app, dominio, perfil)
    try:
        with banco() as conn, crm_erros.traduzindo():
            conferir_cota(conn, pessoa, plano)
            conn.execute("INSERT INTO conexoes_shopify(pessoa, dominio, formato, perfil, nome) VALUES (?,?,?,?,?)",
                         (pessoa, dominio, formato, perfil, nome))
            if perfil:
                conn.execute("DELETE FROM perfis_shopify_desvinculados WHERE pessoa=? AND perfil=?", (pessoa, perfil))
            else:
                conta = sha256(f"{database.DB_PATH.resolve()}:{pessoa}:{dominio}".encode()).hexdigest()
                chaveiro.gravar_segredo("Clocap: conexão Shopify", conta, app.model_dump_json(), "o app Redirect")
    except IntegrityError:
        raise HTTPException(409, "Já existe uma conexão para esse perfil ou domínio.") from None
    except chaveiro.SemChaveiro:
        raise HTTPException(503, "Não foi possível salvar o app no Chaveiro do Mac.") from None
    return {"dominio": dominio, "formato": formato, "perfil": perfil, "nome": nome, "versao": VERSAO}


@router.post("/manual")
def manual(dados: CadastroManual, request: Request):
    return registrar(titular(request), ShopifyApp.model_validate(dados.model_dump()), dados.formato, nome=dados.nome,
                     plano=planos.da_conta(crm_identidade.pessoa_atual(request)))


@router.post("/perfis/{profile_id}")
def por_perfil(profile_id: str, dados: CadastroPerfil, request: Request):
    pessoa = titular(request)
    pastas_acesso.conferir_perfis(request, [profile_id], "usar")
    _require_profile(profile_id, writable=True)
    info = carregar(profile_id, request)
    apps = info.logins.shopify.apps if info.logins.shopify else None
    if not apps or not apps.redirect:
        raise HTTPException(422, "Configure o app Redirect no perfil.")
    loja = info.store_generation
    formato = loja.format if loja and loja.platform == "shopify" else info.formato_conexao or dados.formato
    if not formato:
        raise HTTPException(422, "Selecione Vitrine ou Checkout.")
    dominio = dominio_valido(apps.redirect)
    with banco() as conn:
        if conn.execute("SELECT 1 FROM conexoes_shopify WHERE pessoa=? AND dominio=?", (pessoa, dominio)).fetchone():
            raise HTTPException(409, "Já existe uma conexão para esse domínio.")
        restaurado = conn.execute("DELETE FROM perfis_shopify_desvinculados WHERE pessoa=? AND perfil=? AND pendente=1", (pessoa, profile_id))
        if restaurado.rowcount:
            return {"pendente": True, "perfil": profile_id, "dominio": dominio, "formato": formato}
    return registrar(pessoa, apps.redirect, formato, profile_id, plano=planos.da_conta(crm_identidade.pessoa_atual(request)))


def cadastro_do_titular(dominio, request):
    pessoa = titular(request)
    with banco() as conn:
        registro = conn.execute("SELECT * FROM conexoes_shopify WHERE pessoa=? AND dominio=?", (pessoa, dominio)).fetchone()
    if not registro:
        raise HTTPException(404, "Conexão não encontrada.")
    if perfil := registro["perfil"]:
        pastas_acesso.conferir_perfis(request, [perfil], "usar")
        _require_profile(perfil, writable=True)
    return registro


def app_manual(registro):
    dominio = registro["dominio"]
    conta = sha256(f"{database.DB_PATH.resolve()}:{registro['pessoa']}:{dominio}".encode()).hexdigest()
    try:
        segredo = chaveiro.ler_segredo("Clocap: conexão Shopify", conta, "o app Shopify")
        return ShopifyApp.model_validate_json(segredo) if segredo else None
    except (ValueError, chaveiro.SemChaveiro):
        raise HTTPException(503, "Não foi possível ler as credenciais da conexão.") from None


@router.post("/{dominio}/consultar/{acao}")
def consultar(dominio: str, acao: Literal["teste", "webhooks"], request: Request):
    registro = cadastro_do_titular(dominio, request)
    if perfil := registro["perfil"]:
        login = carregar(perfil, request).logins.shopify
        app = login.apps.redirect if login and login.apps else None
    else:
        app = app_manual(registro)
    if not app or app.domain.strip().lower().removeprefix("https://").rstrip("/") != dominio:
        raise HTTPException(409, "Confira o domínio e as credenciais do app.")
    try:
        with httpx.Client(timeout=15) as cliente:
            loja = LojaShopify(cliente, app)
            if acao == "webhooks":
                dados = loja.consulta("{webhookSubscriptions(first:50){nodes{topic} pageInfo{hasNextPage}}}", "webhookSubscriptions")
                return {"topicos": [n["topic"] for n in dados["nodes"]], "mais": dados["pageInfo"]["hasNextPage"]}
            loja.consulta("{shop{myshopifyDomain}}", "shop")
            try:
                produtos = loja.consulta("{productsCount{count precision}}", "productsCount")
            except ErroLoja:
                produtos = None
            return {"produtos": produtos}
    except ErroLoja as erro:
        raise HTTPException(422, str(erro).replace("Online Store", "Shopify")) from None


class NomeConexao(BaseModel):
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@router.patch("/{dominio}")
def renomear(dominio: str, dados: NomeConexao, request: Request):
    registro = cadastro_do_titular(dominio, request)
    if registro["perfil"]:
        raise HTTPException(409, "Edite o nome no perfil vinculado.")
    with banco() as conn:
        conn.execute("UPDATE conexoes_shopify SET nome=? WHERE pessoa=? AND dominio=?", (dados.nome, registro["pessoa"], dominio))
    return {"ok": True}


def ocultar_perfil(conn, pessoa, perfil, pendente):
    conn.execute("INSERT OR IGNORE INTO perfis_shopify_desvinculados(pessoa,perfil,pendente) VALUES (?,?,?)",
                 (pessoa, perfil, pendente))


@router.delete("/perfis/{profile_id}")
def desvincular_perfil(profile_id: str, request: Request):
    pessoa = titular(request)
    pastas_acesso.conferir_perfis(request, [profile_id], "usar")
    _require_profile(profile_id, writable=True)
    with banco() as conn:
        removido = conn.execute("DELETE FROM conexoes_shopify WHERE pessoa=? AND perfil=?", (pessoa, profile_id))
        ocultar_perfil(conn, pessoa, profile_id, not removido.rowcount)
    return {"ok": True}


@router.delete("/{dominio}")
def desvincular(dominio: str, request: Request):
    registro = cadastro_do_titular(dominio, request)
    with banco() as conn:
        conn.execute("DELETE FROM conexoes_shopify WHERE pessoa=? AND dominio=?", (registro["pessoa"], dominio))
        if registro["perfil"]:
            ocultar_perfil(conn, registro["pessoa"], registro["perfil"], False)
    return {"ok": True}


@router.get("/manual/{dominio}")
def detalhes_manual(dominio: str, request: Request, response: Response):
    registro = cadastro_do_titular(dominio, request)
    if registro["perfil"]:
        raise HTTPException(409, "Use a conexão do perfil.")
    app = app_manual(registro)
    if not app:
        raise HTTPException(409, "Credenciais não encontradas no Chaveiro.")
    response.headers["Cache-Control"] = "no-store"
    return {**app.model_dump(), "nome": registro["nome"] or dominio, "formato": registro["formato"]}


@router.put("/manual/{anterior}")
def editar_manual(anterior: str, dados: CadastroManual, request: Request):
    registro = cadastro_do_titular(anterior, request)
    if registro["perfil"]:
        raise HTTPException(409, "Use a conexão do perfil.")
    pessoa = registro["pessoa"]
    app = ShopifyApp.model_validate(dados.model_dump())
    dominio = dominio_valido(app)
    if app != app_manual(registro):
        validar_loja(app, dominio)
    try:
        with banco() as conn:
            atualizados = conn.execute("UPDATE conexoes_shopify SET dominio=?, nome=?, formato=? WHERE pessoa=? AND dominio=? AND perfil IS NULL",
                                       (dominio, dados.nome, dados.formato, pessoa, anterior))
            if not atualizados.rowcount:
                raise HTTPException(409, "A conexão mudou. Reabra a edição.")
            conta = sha256(f"{database.DB_PATH.resolve()}:{pessoa}:{dominio}".encode()).hexdigest()
            chaveiro.gravar_segredo("Clocap: conexão Shopify", conta, app.model_dump_json(), "o app Shopify")
    except IntegrityError:
        raise HTTPException(409, "Já existe uma conexão para esse domínio.") from None
    except chaveiro.SemChaveiro:
        raise HTTPException(503, "Não foi possível salvar as credenciais no Chaveiro.") from None
    return {"ok": True}


@router.put("/perfis/{profile_id}")
def editar_perfil(profile_id: str, dados: CadastroManual, request: Request):
    titular(request)
    pastas_acesso.conferir_perfis(request, [profile_id], "usar")
    perfil = _require_profile(profile_id, writable=True)
    app = ShopifyApp.model_validate(dados.model_dump())
    dominio = dominio_valido(app)
    info = carregar(profile_id, request)
    apps = info.logins.shopify.apps if info.logins.shopify else None
    if not apps or not apps.redirect:
        raise HTTPException(409, "O app Redirect não está configurado no perfil.")
    try:
        with banco() as conn:
            vinculada = conn.execute("SELECT 1 FROM conexoes_shopify WHERE perfil=?", (profile_id,)).fetchone()
            if vinculada and apps.redirect != app:
                validar_loja(app, dominio, profile_id)
            conn.execute("UPDATE conexoes_shopify SET dominio=?, formato=? WHERE perfil=?", (dominio, dados.formato, profile_id))
            apps.redirect = app
            info.nome_conexao = dados.nome if dados.nome != perfil["name"] else None
            if info.store_generation and info.store_generation.platform == "shopify":
                info.store_generation.format = dados.formato
            else:
                info.formato_conexao = dados.formato
            gravar(profile_id, info, request)
    except IntegrityError:
        raise HTTPException(409, "Já existe uma conexão para esse domínio.") from None
    return {"ok": True}
