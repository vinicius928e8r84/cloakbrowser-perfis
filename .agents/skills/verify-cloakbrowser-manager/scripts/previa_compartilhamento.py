import argparse
import json
import os
import socket
import sys
from pathlib import Path

from starlette.routing import Mount, Route
from starlette.responses import JSONResponse
from starlette.staticfiles import StaticFiles

import verificar

WEB = verificar.REPO / ".plans" / "web-compartilhamento"
EXEMPLO = {
    "endereco": "servidor.interno",
    "conectado": True,
    "versao": "1.8.2",
    "anterior": "1.8.1",
    "maquinas": ["Mac do escritório", "Mac de suporte"],
    "gb": 186,
    "capacidade": 500,
    "latencia": 42,
    "disponibilidade": "99,98%",
    "backups": ["Hoje às 03:00", "Ontem às 03:00"],
}
RESERVADOS = ("servidor", "compartilhamento", "entrada", "versao-combinada", "atualizacao", "subida")
ESTADOS = {
    "/api/entrada": {"ligado": False, "abrir_sozinho": False, "faixa": False},
    "/api/compartilhamento": {"ligado": False},
    "/api/atualizacao": {"ligado": False, "automatica": False, "aplicando": False},
    "/api/subida": {"ativo": False, "aguardando": 0, "erro": None},
}


def responder(dados, codigo=200):
    return JSONResponse(dados, status_code=codigo, headers={"Cache-Control": "private, no-store"})


def consultar(pessoa, recurso):
    if not pessoa or pessoa.get("virtual", True) or not pessoa.get("ativo"):
        return responder({"detail": "Entre com sua conta."}, 401)
    papel = pessoa.get("papel")
    if papel not in {"admin", "fundador"} or (recurso == "servidor" and papel != "fundador"):
        return responder({"detail": "Acesso restrito."}, 403)
    if recurso == "servidor":
        return responder(EXEMPLO)
    if recurso == "conta":
        return responder({"conta": pessoa["id"], "papel": papel, "usado": 2.4, "limite": 10, "versoes": 12})
    return responder({"detail": "Recurso indisponível."}, 404)


def proteger(request):
    if request.method == "GET" and request.url.path in ESTADOS:
        return responder(ESTADOS[request.url.path])
    return responder({"detail": "Operação indisponível nesta prévia."}, 403)


def instalar(app, pessoa_atual, web):
    def ler(request):
        return consultar(pessoa_atual(request), request.path_params["recurso"])

    def bloquear(request):
        pessoa = pessoa_atual(request)
        if not pessoa or pessoa.get("virtual", True) or not pessoa.get("ativo"):
            return responder({"detail": "Entre com sua conta."}, 401)
        return proteger(request)

    rotas = [Route("/api/previa/{recurso}", ler, methods=["GET"])]
    for nome in RESERVADOS:
        for sufixo in ("", "/{resto:path}"):
            rotas.append(Route("/api/" + nome + sufixo, bloquear, methods=["GET", "POST", "PATCH", "PUT", "DELETE"]))
    arquivos = StaticFiles(directory=web, html=True)
    rotas.append(Route("/", arquivos, methods=["GET"]))
    for caminho in web.iterdir():
        if caminho.is_dir():
            rotas.append(Mount("/" + caminho.name, app=StaticFiles(directory=caminho)))
        elif caminho.is_file():
            rotas.append(Route("/" + caminho.name, arquivos, methods=["GET"]))
    app.router.routes[:0] = rotas


def conta_do_sistema():
    sistema, nome = {
        "darwin": ("macOS", "Teste-MacBook"),
        "linux": ("Linux", "Teste-Linux"),
        "win32": ("Windows", "Teste-Windowns"),
    }[sys.platform]
    arquivo = Path.home() / ".config/clocap/testes/contas.json"
    conta = json.loads(arquivo.read_text(encoding="utf-8"))[sistema]
    if conta.get("nome") != nome or not conta.get("email") or not conta.get("senha"):
        raise SystemExit("Conta Pro de teste do sistema indisponível.")
    return conta


def iniciar(porta):
    if not (WEB / "index.html").is_file():
        raise SystemExit("Compile a prévia de compartilhamento antes de iniciar.")
    if not 1024 <= porta <= 65535 or porta == 8080:
        raise SystemExit("Escolha uma porta de teste livre.")
    with socket.socket() as teste:
        teste.bind(("127.0.0.1", porta))
    conta = conta_do_sistema()
    os.umask(0o077)
    pasta = Path.home() / ".config/clocap/testes/execucoes" / f"web-compartilhamento-{porta}"
    pasta.mkdir(mode=0o700, parents=True, exist_ok=False)
    (pasta / "casa").mkdir()
    ambiente = verificar.ambiente_do_manager(pasta, porta, "teste")
    os.environ.clear()
    os.environ.update(ambiente)
    sys.path.insert(0, str(verificar.REPO))
    from backend import crm_identidade, database, pessoas, planos

    if database.DATA_DIR != pasta / verificar.NOME_DOS_DADOS:
        raise SystemExit("Diretório isolado indisponível.")
    database.init_db()
    (database.DATA_DIR / "exigir-login-web").touch(mode=0o600)
    with database.get_db() as conn:
        pessoa = pessoas.criar(conn, conta["nome"], conta["email"], "admin", conta["senha"])
        if pessoa["papel"] != "admin" or planos.da_conta(pessoa) != "pro":
            raise SystemExit("Patente da conta de teste incorreta.")
    crm_identidade.cookie_sessao = lambda: f"clocap_previa_{porta}"
    from backend.main import app

    instalar(app, crm_identidade.pessoa_atual, WEB)
    verificar.servir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--porta", type=int, required=True)
    iniciar(parser.parse_args().porta)
