import getpass
import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import lote_impressao

SUBIDA = "--servir"
DIRETO = "--direto"
REPOSITORIO = "vinicius928e8r84/cloakbrowser-perfis"
VERSAO_INSTALADA = "1.0.1"
DMG = b"dmg de prova do lote " * 4096
MAC = (
    "Mac: cb-atualizacao-135 (head {head}): baixar, conferir e trocar o app instalado "
    "(.dmg com hdiutil, codesign, open), esperar o perfil aberto fechar e voltar ao app antigo"
)
PASTAS_DO_SERVIDOR = ("comum/macs", "comum/catalogo", "comum/aquecimento", "comum/aquecimento-tentativas")


def no_lote():
    return os.environ.get("LOTE_PRS", "137,139,140").split(",")


def heads():
    return dict(par.split("=") for par in os.environ.get("LOTE_HEADS", "").split(",") if "=" in par)


def conferir(pr, rotulo, ok, extra=""):
    marca = f"[#{pr}] " if pr else ""
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {marca}{rotulo} {extra}".rstrip() + "\n")
    sys.stdout.flush()
    conferir.falhou = conferir.falhou or not ok


conferir.falhou = False


def porta_livre():
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        return soquete.getsockname()[1]


def lancamento(porta, versao):
    bom = hashlib.sha256(DMG).hexdigest()
    digest = "0" * 64 if versao == "1.0.4" else bom
    nome = f"CloakBrowser-Manager-v{versao}-universal.dmg"
    url = f"http://127.0.0.1:{porta}/dl/{versao}"
    return {
        "tag_name": f"v{versao}",
        "assets": [
            {"name": nome, "browser_download_url": f"{url}/{nome}", "size": len(DMG), "digest": f"sha256:{digest}"},
            {"name": "SHA256SUMS", "browser_download_url": f"{url}/SHA256SUMS"},
        ],
    }


def github_falso(porta, pedidos):
    class Pedido(BaseHTTPRequestHandler):
        def do_GET(self):
            pedidos.append(self.path)
            partes = self.path.strip("/").split("/")
            if self.path.endswith("/releases/latest"):
                corpo = json.dumps(lancamento(porta, "1.0.2")).encode()
            elif "/releases/tags/v" in self.path:
                corpo = json.dumps(lancamento(porta, partes[-1].removeprefix("v"))).encode()
            elif partes[-1] == "SHA256SUMS":
                nome = f"CloakBrowser-Manager-v{partes[-2]}-universal.dmg"
                corpo = f"{hashlib.sha256(DMG).hexdigest()}  {nome}\n".encode()
            else:
                corpo = DMG[:-1] + b"X" if partes[-2] == "1.0.3" else DMG
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *args):
            return None

    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Pedido)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor


def apontar_para_os_falsos():
    from backend import atualizacao_release, versao_combinada
    from backend.servidor_transporte import TransporteSftp

    base = f"http://127.0.0.1:{os.environ['PROVA_GITHUB']}/repos/{REPOSITORIO}/releases"
    atualizacao_release.API = base
    versao_combinada.ULTIMA_DO_MANAGER = f"{base}/latest"
    extras = ["-o", f"Port={os.environ['PROVA_PORTA_SSH']}", "-o", f"IdentityFile={os.environ['PROVA_CHAVE']}"]
    original = TransporteSftp._opcoes_ssh
    TransporteSftp._opcoes_ssh = lambda self: [*original(self), *extras, "-o", "IdentitiesOnly=yes"]


def servir():
    from unittest.mock import AsyncMock, MagicMock

    import uvicorn

    from backend import chaveiro, entrada, mac_settings, main, servidor_config, servidor_routes

    apontar_para_os_falsos()
    known_hosts = servidor_config.arquivo_known_hosts()
    known_hosts.parent.mkdir(parents=True, exist_ok=True)
    known_hosts.write_text(Path(os.environ["PROVA_KNOWN_HOSTS"]).read_text())
    arquivo = Path(os.environ["PROVA_CHAVEIRO"])
    chaveiro.ler_senha = lambda: arquivo.read_text() if arquivo.exists() else None
    chaveiro.gravar_senha = lambda senha: arquivo.write_text(senha)
    entrada.filevault = lambda: "desligado"
    nome = os.environ["PROVA_NOME_DO_MAC"]
    mac_settings.default_mac_name = lambda: nome
    aparelho = nome.lower().replace(" ", "-")
    servidor_routes.ler_status_da_rede = lambda: {"Self": {"HostName": aparelho, "DNSName": f"{aparelho}.exemplo.ts.net."}}
    main.browser_mgr.vnc.validate_available = MagicMock()
    main.browser_mgr.vnc.cleanup_stale = AsyncMock()
    main.browser_mgr.cleanup_stale = AsyncMock()
    uvicorn.run(main.app, host="127.0.0.1", port=int(os.environ["PROVA_PORTA"]))


def direto():
    import httpx

    from backend import atualizacao_release as release
    from backend.servidor_transporte import ErroDeTransporte, TransporteSftp

    apontar_para_os_falsos()
    base = Path(os.environ["PROVA_BASE"])
    destino = base / "baixado" / "manager.dmg"
    with httpx.Client() as cliente:
        soma = release.baixar_conferido(release.lancamento_da_versao("1.0.2", cliente), destino, cliente)
        conferir(137, "baixa o .dmg do lançamento e confere o SHA-256", soma == hashlib.sha256(destino.read_bytes()).hexdigest())
        for versao, frase in (("1.0.3", "não bate com o SHA-256 publicado"), ("1.0.4", "não bate com o que o GitHub registra")):
            destino.unlink(missing_ok=True)
            try:
                release.baixar_conferido(release.lancamento_da_versao(versao, cliente), destino, cliente)
                recusa = None
            except release.AtualizacaoRecusada as erro:
                recusa = erro
            sobra = list(destino.parent.iterdir())
            ok = recusa is not None and frase in recusa.mensagem and recusa.definitiva and not sobra
            conferir(137, f"{versao}: recusa \"{frase}\" e não deixa arquivo", ok, recusa.mensagem if recusa else "aceitou")
    if "139" not in no_lote():
        return
    transporte = TransporteSftp("127.0.0.1", getpass.getuser(), base / "known_hosts", base="outra-base-vazia")
    try:
        transporte.gravar_varios({"comum/aquecimento-tentativas/perfil-de-prova.json": b'{"dia": "hoje"}'})
        erro = None
    except ErroDeTransporte as falha:
        erro = str(falha)
    criado = base / "servidor" / "outra-base-vazia" / "comum" / "aquecimento-tentativas" / "perfil-de-prova.json"
    conferir(139, "gravar vários numa base vazia cria comum/aquecimento-tentativas", erro is None and criado.is_file(), erro or "")


def chamar(porta, metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(
        f"http://127.0.0.1:{porta}{caminho}", data=dados, method=metodo, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(pedido, timeout=300) as resposta:
            return resposta.status, json.loads(resposta.read() or b"null")
    except urllib.error.HTTPError as erro:
        return erro.code, json.loads(erro.read() or b"null")


def subir_o_sshd(base, porta_ssh):
    chaves = base / "chaves"
    chaves.mkdir(parents=True)
    for nome in ("servidor", "cliente"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(chaves / nome)], check=True)
    (chaves / "authorized_keys").write_text((chaves / "cliente.pub").read_text())
    publica = (chaves / "servidor.pub").read_text().split()
    (base / "known_hosts").write_text(f"[127.0.0.1]:{porta_ssh} {publica[0]} {publica[1]}\n")
    (base / "servidor").mkdir()
    configuracao = base / "sshd_config"
    configuracao.write_text(
        f"Port {porta_ssh}\nListenAddress 127.0.0.1\nHostKey {chaves / 'servidor'}\n"
        f"AuthorizedKeysFile {chaves / 'authorized_keys'}\nPidFile {base / 'sshd.pid'}\n"
        "UsePAM no\nStrictModes no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n"
        f"Subsystem sftp /usr/lib/openssh/sftp-server -d {base / 'servidor'}\n"
    )
    log = open(base / "log-sshd.txt", "ab")
    processo = subprocess.Popen(["/usr/sbin/sshd", "-D", "-e", "-f", str(configuracao)], stdout=log, stderr=log)
    time.sleep(1)
    return processo


def ambiente(arvore, base, nome, porta, portas):
    pasta = base / nome.replace(" ", "-")
    (pasta / "casa").mkdir(parents=True)
    variaveis = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    variaveis.update(
        HOME=str(pasta / "casa"),
        LIC_OFF="1",
        CB_VERSION=VERSAO_INSTALADA,
        CLOAKBROWSER_MANAGER_DATA_DIR=str(pasta / "dados do Mac"),
        CLOAKBROWSER_CACHE_DIR=str(pasta / "cache"),
        CLOAKBROWSER_MANAGER_RESTIC=os.environ["PROVA_RESTIC"],
        PROVA_NOME_DO_MAC=nome,
        PROVA_PORTA=str(porta),
        PROVA_PORTA_SSH=str(portas["ssh"]),
        PROVA_GITHUB=str(portas["github"]),
        PROVA_CHAVE=str(base / "chaves" / "cliente"),
        PROVA_KNOWN_HOSTS=str(base / "known_hosts"),
        PROVA_CHAVEIRO=str(pasta / "chaveiro.txt"),
        PROVA_BASE=str(base),
        PYTHONPATH=str(arvore),
    )
    return variaveis


def subir_o_manager(arvore, base, nome, portas):
    porta = porta_livre()
    variaveis = ambiente(arvore, base, nome, porta, portas)
    log = open(base / f"log-{nome.replace(' ', '-')}.txt", "ab")
    processo = subprocess.Popen([sys.executable, __file__, SUBIDA], cwd=arvore, env=variaveis, stdout=log, stderr=log)
    for _ in range(240):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/status", timeout=2).read()
            return processo, porta
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    processo.terminate()
    raise SystemExit(f"o Manager {nome} não subiu")


def entrar(porta, papel):
    corpo = {"endereco": "127.0.0.1", "conta": getpass.getuser()}
    ok = chamar(porta, "PUT", "/api/servidor", corpo)[0] == 200
    ok = ok and chamar(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200
    st, senha = chamar(porta, "POST", "/api/entrada/senha")
    return ok and st == 200 and senha == {"papel": papel} and chamar(porta, "POST", "/api/entrada/concluir")[0] == 200


def esperar(porta, vale):
    for _ in range(60):
        estado = chamar(porta, "GET", "/api/atualizacao")[1]
        if vale(estado):
            return estado
        time.sleep(0.5)
    return estado


def combinada_no_servidor(a, pedidos, raiz):
    registro = raiz / "comum" / "versao-combinada.json"
    combinada = {"manager": "1.0.5", "navegador": "146.0.7680.177.2", "por": "Mac Pro de teste", "quando": "2026-12-10"}
    registro.write_text(json.dumps(combinada))
    _, versao = chamar(a, "GET", "/api/versao-combinada")
    pecas = [p["peca"] for p in versao.get("pecas", [])]
    ok = versao.get("estado") == "difere" and versao.get("combinada", {}).get("manager") == "1.0.5" and "manager" in pecas
    conferir(137, "lê a versão combinada (Manager 1.0.5) gravada no servidor SFTP de teste", ok, versao.get("mensagem", ""))
    chamar(a, "POST", "/api/atualizacao/conferir")
    estado = esperar(a, lambda e: e["manager"]["versao"] == "1.0.5")
    ok = estado["manager"]["fase"] == "indisponivel" and estado["manager"]["versao"] == "1.0.5"
    conferir(137, "a versão combinada do servidor (1.0.5) vence a do GitHub (1.0.2) como alvo", ok, estado["manager"]["mensagem"])
    conferir(137, "sem chave Pro, o navegador combinado fica \"sem chave\"", estado["navegador"]["fase"] == "sem_chave")
    conferir(137, "nada foi baixado fora do app instalado", not [p for p in pedidos if "/dl/" in p])
    registro.unlink()


def trecho_139(a, raiz):
    pr = 139 if "139" in no_lote() else None
    if pr:
        conferir(pr, "o servidor SFTP de teste começa vazio", not any(raiz.parent.iterdir()))
    else:
        for pasta in PASTAS_DO_SERVIDOR:
            (raiz / pasta).mkdir(parents=True)
        sys.stdout.write("OK     sem a #139 no lote, o servidor de teste já nasce com as pastas comuns\n")
    conferir(pr, "o Mac A entra no servidor vazio como primeiro Mac", entrar(a, "primeiro"))
    _, situacao = chamar(a, "POST", "/api/compartilhamento/conferir")
    conferir(pr, "entrar no compartilhamento fala com o servidor", situacao.get("servidor") is True, str(situacao.get("motivo", "")))
    conferir(pr, "o Mac A aparece na lista dos Macs", "Mac A" in [m["nome"] for m in situacao.get("macs", [])])
    st, perfil = chamar(a, "POST", "/api/profiles", {"name": "Loja do lote"})
    conferir(pr, "criar perfil responde 201", st == 201, str(st))
    conferir(pr, "o catálogo tem o perfil", st == 201 and (raiz / "comum" / "catalogo" / f"{perfil['id']}.json").is_file())
    conferir(pr, "o restic guardou o perfil", st == 201 and (raiz / "perfis" / perfil["id"] / "restic" / "config").is_file())
    st, listas = chamar(a, "GET", "/api/aquecimento/listas")
    conferir(pr, "as listas comuns ganham a versão 1", st == 200 and listas.get("versao") == 1, str(st))
    return perfil if st else None


def trecho_137(a, pedidos, dados_de_a, raiz):
    estado = chamar(a, "GET", "/api/atualizacao")[1]
    conferir(137, "com o compartilhamento ligado, a atualização sozinha começa ligada", estado["ligado"] and estado["automatica"])
    chamar(a, "POST", "/api/atualizacao/conferir")
    estado = esperar(a, lambda e: e["manager"]["fase"] not in ("em_dia", "baixando"))["manager"]
    ok = estado["fase"] == "indisponivel" and estado["versao"] == "1.0.2" and "não é o app instalado" in estado["mensagem"]
    conferir(137, "acha a 1.0.2 no GitHub falso e, fora do app instalado, não troca nada", ok, estado["mensagem"])
    conferir(137, "nada foi baixado fora do app instalado", not [p for p in pedidos if "/dl/" in p], str(pedidos[-3:]))
    st, desligada = chamar(a, "PUT", "/api/atualizacao", {"automatica": False})
    guardado = json.loads((dados_de_a / "settings.json").read_text())
    ok = st == 200 and desligada["automatica"] is False and guardado.get("atualizacao_automatica") is False
    conferir(137, "\"Atualizar este Mac sozinho\" desliga e fica gravado", ok)
    time.sleep(4)
    antes = len(pedidos)
    chamar(a, "POST", "/api/atualizacao/conferir")
    time.sleep(3)
    estado = chamar(a, "GET", "/api/atualizacao")[1]
    novos = pedidos[antes:]
    ok = not novos and estado["manager"]["fase"] == "em_dia"
    conferir(137, "desligada, conferir não procura no GitHub", ok, f"{estado['manager']['fase']} {novos}")
    conferir(137, "liga de novo", chamar(a, "PUT", "/api/atualizacao", {"automatica": True})[1]["automatica"] is True)
    antes = len(pedidos)
    chamar(a, "POST", "/api/atualizacao/conferir")
    chamar(a, "PUT", "/api/atualizacao", {"automatica": False})
    time.sleep(4)
    estado = chamar(a, "GET", "/api/atualizacao")[1]
    ok = estado["automatica"] is False and estado["manager"]["fase"] == "em_dia"
    rotulo = "desligada no meio de um ciclo, o ciclo em curso para e não deixa atualização marcada"
    conferir(137, rotulo, ok, f"{estado['manager']['fase']} {estado['manager']['versao']} {pedidos[antes:]}")
    chamar(a, "PUT", "/api/atualizacao", {"automatica": True})
    combinada_no_servidor(a, pedidos, raiz)
    sys.stdout.write(f"FORA   [#137] {MAC.format(head=heads().get('137', '?')[:7])}\n")


def trecho_140(a, b, perfil, raiz):
    pid = perfil["id"]
    cookies = Path(perfil["user_data_dir"]) / "Default" / "Cookies"
    cookies.parent.mkdir(parents=True, exist_ok=True)
    cookies.write_bytes(os.urandom(20 * 1024 * 1024))
    conferir(140, "o Mac A envia o perfil com 20 MB", chamar(a, "PUT", f"/api/profiles/{pid}", {"notes": "com dados"})[0] == 200)
    st, arquivado = chamar(a, "POST", f"/api/profiles/{pid}/archive")
    conferir(140, "o Mac A arquiva o perfil", st == 200 and arquivado["archived_at"], str(st))
    versoes = sorted(p.name for p in (raiz / "perfis" / pid / "restic" / "snapshots").iterdir())
    conferir(140, "o Mac B entra como outro Mac", entrar(b, "outro"))
    conferir(140, "o Mac B confere o catálogo", chamar(b, "POST", "/api/catalogo/conferir")[0] == 200)
    _, visto = chamar(b, "GET", f"/api/profiles/{pid}")
    conferir(140, "o Mac B vê o perfil arquivado pelo A", visto.get("archived_at") == arquivado["archived_at"])
    comeco = time.monotonic()
    st, resposta = chamar(b, "POST", f"/api/profiles/{pid}/archive")
    levou = time.monotonic() - comeco
    conferir(140, "o Mac B arquiva de novo: 200 na hora", st == 200 and levou < 2, f"{st} em {levou:.3f} s")
    conferir(140, "a data do arquivamento é a do Mac A", resposta.get("archived_at") == arquivado["archived_at"])
    conferir(140, "nenhum dado do perfil foi baixado no Mac B", not Path(visto["user_data_dir"]).exists())
    trava = chamar(b, "GET", f"/api/servidor/perfis/{pid}/trava")[1]
    conferir(140, "nenhuma trava ficou no servidor", trava == {"trava": None}, str(trava))
    depois = sorted(p.name for p in (raiz / "perfis" / pid / "restic" / "snapshots").iterdir())
    conferir(140, "nenhuma versão nova do perfil no servidor", depois == versoes)


def prova(arvore, base):
    base.mkdir(parents=True)
    prs = no_lote()
    portas = {"ssh": porta_livre(), "github": porta_livre()}
    pedidos = []
    github = github_falso(portas["github"], pedidos)
    sshd = subir_o_sshd(base, portas["ssh"])
    raiz = base / "servidor" / "cloakbrowser"
    a, porta_a = subir_o_manager(arvore, base, "Mac A", portas)
    b, porta_b = subir_o_manager(arvore, base, "Mac B", portas)
    conferir(None, "o sshd de teste e os Managers Mac A e Mac B subiram", sshd.poll() is None)
    try:
        perfil = trecho_139(porta_a, raiz)
        if "137" in prs:
            trecho_137(porta_a, pedidos, base / "Mac-A" / "dados do Mac", raiz)
        if "140" in prs and perfil:
            trecho_140(porta_a, porta_b, perfil, raiz)
        if "136" in prs:
            ferramentas = (chamar, conferir, entrar)
            lote_impressao.trecho_136(porta_a, porta_b, raiz, ferramentas, arvore, base / "impressao", "140" in prs)
        sys.stdout.flush()
        variaveis = ambiente(arvore, base, "direto", 0, portas)
        feito = subprocess.run([sys.executable, __file__, DIRETO], cwd=arvore, env=variaveis, check=False)
        conferir(None, "o passo direto (download e gravar vários) chegou ao fim", feito.returncode == 0)
    finally:
        for processo in (a, b, sshd):
            processo.terminate()
            processo.wait(timeout=30)
        github.shutdown()
    conferir(None, "o sshd e os dois Managers de teste pararam", all(p.poll() is not None for p in (a, b, sshd)))
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    elif sys.argv[1:] == [DIRETO]:
        direto()
        sys.exit(1 if conferir.falhou else 0)
    else:
        sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
