import getpass
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SUBIDA = "--servir"
URL_DAS_LISTAS = "/api/aquecimento/listas"


def opcoes_do_servidor_de_teste():
    return [
        "-o", f"Port={os.environ['PROVA_PORTA_SSH']}",
        "-o", f"IdentityFile={os.environ['PROVA_CHAVE']}",
        "-o", "IdentitiesOnly=yes",
    ]


def apontar_para_o_servidor_de_teste(transporte_sftp):
    original = transporte_sftp._opcoes_ssh
    transporte_sftp._opcoes_ssh = lambda self: [*original(self), *opcoes_do_servidor_de_teste()]


def servir():
    from unittest.mock import AsyncMock, MagicMock

    import uvicorn

    from backend import chaveiro, entrada, main, servidor_config, servidor_routes
    from backend.servidor_transporte import TransporteSftp

    apontar_para_o_servidor_de_teste(TransporteSftp)
    known_hosts = servidor_config.arquivo_known_hosts()
    known_hosts.parent.mkdir(parents=True, exist_ok=True)
    known_hosts.write_text(Path(os.environ["PROVA_KNOWN_HOSTS"]).read_text())
    arquivo = Path(os.environ["PROVA_CHAVEIRO"])
    chaveiro.ler_senha = lambda: arquivo.read_text() if arquivo.exists() else None
    chaveiro.gravar_senha = lambda senha: arquivo.write_text(senha)
    entrada.filevault = lambda: "desligado"
    servidor_routes.ler_status_da_rede = lambda: {"Self": {"HostName": "mac-de-prova", "DNSName": "mac-de-prova.exemplo.ts.net."}}
    if sys.platform != "darwin":
        main.browser_mgr.vnc.validate_available = MagicMock()
        main.browser_mgr.vnc.cleanup_stale = AsyncMock()
        main.browser_mgr.cleanup_stale = AsyncMock()
    uvicorn.run(main.app, host="127.0.0.1", port=int(os.environ["PROVA_PORTA"]))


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


def conferir(rotulo, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {rotulo} {extra}\n")
    sys.stdout.flush()
    if not ok:
        conferir.falhou = True


conferir.falhou = False


def subir_o_sshd(base, porta_ssh, sshd):
    chaves = base / "chaves"
    chaves.mkdir()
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
    processo = subprocess.Popen([str(Path(sshd).resolve()), "-D", "-e", "-f", str(configuracao)], stdout=log, stderr=log)
    time.sleep(1)
    return processo


def subir_o_manager(repo, base, porta, porta_ssh):
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    ambiente.update(
        HOME=str(base / "casa"),
        CLOAKBROWSER_MANAGER_DATA_DIR=str(base / "dados do Mac"),
        CLOAKBROWSER_CACHE_DIR=str(base / "cache"),
        CLOAKBROWSER_MANAGER_RESTIC=os.environ["PROVA_RESTIC"],
        PROVA_PORTA=str(porta),
        PROVA_PORTA_SSH=str(porta_ssh),
        PROVA_CHAVE=str(base / "chaves" / "cliente"),
        PROVA_KNOWN_HOSTS=str(base / "known_hosts"),
        PROVA_CHAVEIRO=str(base / "chaveiro.txt"),
        PYTHONPATH=str(repo),
    )
    (base / "casa").mkdir()
    log = open(base / "log-manager.txt", "ab")
    processo = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), SUBIDA], cwd=repo, env=ambiente, stdout=log, stderr=log
    )
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/status", timeout=2).read()
            return processo
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    processo.terminate()
    raise SystemExit("o Manager não subiu")


def arvore(raiz):
    pastas = (c.relative_to(raiz).as_posix() for c in Path(raiz).rglob("*") if c.is_dir())
    return sorted(p for p in pastas if "/restic/" not in p)


def gravar_varios_direto(repo, base, porta_ssh):
    sys.path.insert(0, str(repo))
    os.environ.update(PROVA_PORTA_SSH=str(porta_ssh), PROVA_CHAVE=str(base / "chaves" / "cliente"))
    from backend.servidor_transporte import ErroDeTransporte, TransporteSftp

    apontar_para_o_servidor_de_teste(TransporteSftp)
    transporte = TransporteSftp("127.0.0.1", getpass.getuser(), base / "known_hosts", base="outra-base-vazia")
    try:
        transporte.gravar_varios({"comum/aquecimento-tentativas/perfil-de-prova.json": b'{"dia": "hoje"}'})
    except ErroDeTransporte as erro:
        return str(erro)
    return None


def prova(repo, base, porta, porta_ssh, sshd):
    sshd_processo = subir_o_sshd(base, porta_ssh, sshd)
    servidor = base / "servidor"
    raiz = servidor / "cloakbrowser"
    conferir("o servidor SFTP de teste começa vazio", not any(servidor.iterdir()))
    manager = subir_o_manager(repo, base, porta, porta_ssh)
    (base / "pids.txt").write_text(f"{sshd_processo.pid}\n{manager.pid}")
    try:
        corpo = {"endereco": "127.0.0.1", "conta": getpass.getuser()}
        conferir("grava o servidor", chamar(porta, "PUT", "/api/servidor", corpo)[0] == 200)
        conferir("liga o compartilhamento", chamar(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200)
        st, senha = chamar(porta, "POST", "/api/entrada/senha")
        conferir("o Mac cria a senha (primeiro Mac)", st == 200 and senha == {"papel": "primeiro"}, f"{st} {senha}")
        st, pronto = chamar(porta, "POST", "/api/entrada/concluir")
        conferir("conclui a entrada", st == 200, f"{st}")
        _, situacao = chamar(porta, "POST", "/api/compartilhamento/conferir")
        conferir("entrar no compartilhamento fala com o servidor", situacao.get("servidor") is True, str(situacao.get("motivo", "")))
        conferir("o Mac aparece na lista dos Macs", [m["nome"] for m in situacao.get("macs", [])] != [], str(situacao.get("macs")))
        st, perfil = chamar(porta, "POST", "/api/profiles", {"name": "Perfil de prova"})
        conferir("criar perfil responde 201", st == 201, f"{st} {perfil.get('detail', '') if isinstance(perfil, dict) else ''}")
        if st == 201:
            conferir("o catálogo tem o perfil", (raiz / "comum" / "catalogo" / f"{perfil['id']}.json").is_file())
            conferir("o restic guardou o perfil", (raiz / "perfis" / perfil["id"] / "restic" / "config").is_file())
        st, listas = chamar(porta, "GET", URL_DAS_LISTAS)
        conferir("as listas comuns ganham a versão 1", st == 200 and listas.get("versao") == 1, f"{st}")
    finally:
        manager.terminate()
        manager.wait(timeout=30)
    erro = gravar_varios_direto(repo, base, porta_ssh)
    conferir("gravar vários cria comum/aquecimento-tentativas", erro is None and (servidor / "outra-base-vazia" / "comum" / "aquecimento-tentativas" / "perfil-de-prova.json").is_file(), erro or "")
    sshd_processo.terminate()
    sshd_processo.wait(timeout=30)
    sys.stdout.write("Pastas no servidor:\n" + "".join(f"  {p}\n" for p in arvore(servidor)))
    conferir("o Manager e o sshd de teste pararam", manager.poll() is not None and sshd_processo.poll() is not None)
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        repo, base, porta, porta_ssh, sshd = sys.argv[1:6]
        sys.exit(prova(Path(repo).resolve(), Path(base).resolve(), int(porta), int(porta_ssh), sshd))
