import hashlib
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SUBIDA = "--servir"


def servir():
    from unittest.mock import AsyncMock, MagicMock

    import uvicorn

    from backend import browser_manager, chaveiro, emprestimo, entrada, main, rede_privada, servidor_routes
    from backend.servidor_transporte import ErroDeTransporte, TransporteLocal

    arquivo = Path(os.environ["PROVA_CHAVEIRO"])
    chaveiro.ler_senha = lambda: arquivo.read_text() if arquivo.exists() else None
    chaveiro.gravar_senha = lambda senha: arquivo.write_text(senha)
    entrada.filevault = lambda: "desligado"

    def testar(pasta, status, endereco):
        try:
            pasta.testar()
        except ErroDeTransporte:
            return rede_privada.SERVIDOR_SEM_RESPOSTA
        return rede_privada.TUDO_CERTO

    servidor_routes._testar = testar

    class ServidorQueCai(TransporteLocal):
        def testar(self):
            if (self.raiz.parent / "fora-do-ar").exists():
                raise ErroDeTransporte("servidor fora do ar")
            super().testar()

        def _caminho(self, relativo):
            if (self.raiz.parent / "fora-do-ar").exists():
                raise ErroDeTransporte("servidor fora do ar")
            return super()._caminho(relativo)

    servidor_routes.TransporteSftp = lambda *a, **k: ServidorQueCai(Path(os.environ["PROVA_SERVIDOR"]))
    contexto = MagicMock(pages=[])
    contexto.add_init_script = AsyncMock()
    contexto.close = AsyncMock()
    contexto._cloak_denial_path = None
    browser_manager.launch_persistent_context_async = AsyncMock(return_value=contexto)
    browser_manager.pode_abrir = AsyncMock()
    main.browser_mgr._wait_for_cdp = AsyncMock()
    emprestimo.Emprestimo.repetir_reenvio.__defaults__ = (2.0,)
    if sys.platform != "darwin":
        main.browser_mgr.vnc.validate_available = MagicMock()
        main.browser_mgr.vnc.cleanup_stale = AsyncMock()
        main.browser_mgr.vnc.start_vnc = AsyncMock()
        main.browser_mgr.vnc.stop_vnc = AsyncMock()
        main.browser_mgr.cleanup_stale = AsyncMock()
    uvicorn.run(main.app, host="127.0.0.1", port=int(os.environ["PROVA_PORTA"]))


def chamar(porta, metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(
        f"http://127.0.0.1:{porta}{caminho}",
        data=dados,
        method=metodo,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=120) as resposta:
            return resposta.status, json.loads(resposta.read() or b"null")
    except urllib.error.HTTPError as erro:
        return erro.code, json.loads(erro.read() or b"null")


def conferir(rotulo, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {rotulo} {extra}\n")
    sys.stdout.flush()
    if not ok:
        conferir.falhou = True


conferir.falhou = False


def esperar(condicao, segundos=60):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicao():
            return True
        time.sleep(0.3)
    return False


def subir(repo, base, nome, porta):
    casa = base / f"casa-{nome}"
    casa.mkdir(parents=True, exist_ok=True)
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    ambiente.update(
        HOME=str(casa),
        USERPROFILE=str(casa),
        CLOAKBROWSER_MANAGER_DATA_DIR=str(base / f"dados {nome}"),
        CLOAKBROWSER_CACHE_DIR=str(base / f"cache-{nome}"),
        PROVA_SERVIDOR=str(base / "servidor"),
        PROVA_PORTA=str(porta),
        PROVA_CHAVEIRO=str(base / f"chaveiro-{nome}.txt"),
        PYTHONPATH=str(repo),
    )
    log = open(base / f"log-{nome}.txt", "ab")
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
    raise SystemExit(f"o Manager {nome} não subiu")


def preparar_mac(porta, nome):
    conferir(f"{nome}: nome do Mac", chamar(porta, "PUT", "/api/settings", {"mac_name": nome})[0] == 200)
    corpo = {"endereco": "servidor-de-prova", "conta": "arquivos"}
    conferir(f"{nome}: grava o servidor", chamar(porta, "PUT", "/api/servidor", corpo)[0] == 200)
    conferir(f"{nome}: liga a opção", chamar(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200)
    conferir(f"{nome}: entra no compartilhamento", chamar(porta, "POST", "/api/entrada/senha")[0] == 200)


def arvore(raiz):
    return {
        str(c.relative_to(raiz)): hashlib.sha256(c.read_bytes()).hexdigest()
        for c in sorted(Path(raiz).rglob("*"))
        if c.is_file() and c.name != "SingletonLock"
    }


def copiar_perfil_para(base, nome_origem, nome_destino, perfil_id):
    destino = base / f"dados {nome_destino}"
    destino.mkdir(parents=True, exist_ok=True)
    de = sqlite3.connect(base / f"dados {nome_origem}" / "profiles.db")
    para = sqlite3.connect(destino / "profiles.db")
    de.backup(para)
    para.execute("UPDATE profiles SET user_data_dir = ? WHERE id = ?", (str(destino / "profiles" / perfil_id), perfil_id))
    para.commit()
    para.close()
    de.close()


def abrir(porta, perfil_id):
    return chamar(porta, "POST", f"/api/profiles/{perfil_id}/launch")


def fechar(porta, perfil_id):
    return chamar(porta, "POST", f"/api/profiles/{perfil_id}/stop")[0]


def pendentes(porta):
    return chamar(porta, "GET", "/api/emprestimo")[1]["pendentes"]


def trava_no_servidor(base):
    return any(base.joinpath("servidor").rglob("trava*"))


def prova(repo, base, porta_a, porta_b):
    (base / "servidor").mkdir(parents=True, exist_ok=True)
    pa = subir(repo, base, "Mac A", porta_a)
    processos = [pa]
    (base / "pids.txt").write_text(str(pa.pid))
    try:
        _, perfil = chamar(porta_a, "POST", "/api/profiles", {"name": "Perfil de prova"})
        pid = perfil["id"]
        raiz_a = Path(perfil["user_data_dir"])

        desligado = chamar(porta_a, "GET", "/api/emprestimo")[1]
        conferir("desligado: nada pendente, nada a avisar", desligado == {"pendentes": [], "enviando": [], "encerrando": None, "avisos": []})
        st, _ = abrir(porta_a, pid)
        conferir("desligado: o perfil abre como sempre", st == 200)
        conferir("desligado: fechar não toca o servidor", fechar(porta_a, pid) == 200 and not any((base / "servidor").iterdir()))

        preparar_mac(porta_a, "Mac A")
        copiar_perfil_para(base, "Mac A", "Mac B", pid)
        pb = subir(repo, base, "Mac B", porta_b)
        processos.append(pb)
        (base / "pids.txt").write_text(f"{pa.pid}\n{pb.pid}")
        preparar_mac(porta_b, "Mac B")

        st, _ = abrir(porta_a, pid)
        conferir("A abre o perfil e pega a trava", st == 200 and trava_no_servidor(base))
        (raiz_a / "Default").mkdir(parents=True, exist_ok=True)
        (raiz_a / "Default" / "Cookies").write_bytes(bytes(range(256)) * 40)
        antes = arvore(raiz_a)

        (base / "fora-do-ar").write_text("")
        conferir("servidor fora do ar: A fecha o perfil", fechar(porta_a, pid) == 200)
        conferir("o envio falhou: o perfil aparece como não enviado", pendentes(porta_a) == [pid])
        st, recusa = chamar(porta_a, "POST", f"/api/profiles/{pid}/enviar-agora")
        conferir("Enviar agora sem servidor: recusado, sem soltar a trava", st == 502, recusa.get("detail", ""))
        conferir("os arquivos do perfil continuam no A", arvore(raiz_a) == antes)
        st, _ = abrir(porta_a, pid)
        conferir("este Mac reabre o perfil mesmo sem servidor", st == 200 and pendentes(porta_a) == [])
        conferir("fecha de novo: volta a ficar pendente", fechar(porta_a, pid) == 200 and pendentes(porta_a) == [pid])

        (base / "fora-do-ar").unlink()
        conferir("servidor voltou: o Manager reenvia sozinho", esperar(lambda: pendentes(porta_a) == []))
        conferir("a trava saiu do servidor", not trava_no_servidor(base))
        st, _ = abrir(porta_b, pid)
        conferir("B abre o perfil e recebe os arquivos do A", st == 200 and arvore(base / "dados Mac B" / "profiles" / pid) == antes)
        st, ocupado = abrir(porta_a, pid)
        conferir("A não abre enquanto o B está com o perfil", st == 409 and "Mac B" in json.dumps(ocupado), json.dumps(ocupado)[:80])
        conferir("B fecha e envia", fechar(porta_b, pid) == 200 and pendentes(porta_b) == [])

        abrir(porta_a, pid)
        (base / "fora-do-ar").write_text("")
        fechar(porta_a, pid)
        conferir("A fica com o envio pendente de novo", pendentes(porta_a) == [pid])
        os.kill(pa.pid, signal.SIGKILL)
        pa.wait(timeout=30)
        (base / "fora-do-ar").unlink()
        st, ocupado = abrir(porta_b, pid)
        conferir("com o A desligado, o B não abre (trava do A)", st == 409 and "Mac A" in json.dumps(ocupado), json.dumps(ocupado)[:80])
        pa = subir(repo, base, "Mac A", porta_a)
        processos[0] = pa
        (base / "pids.txt").write_text(f"{pa.pid}\n{pb.pid}")
        conferir("A reabre e envia o que ficou pendente sozinho", esperar(lambda: not trava_no_servidor(base)))
        st, _ = abrir(porta_b, pid)
        conferir("depois do envio o B abre", st == 200)
        fechar(porta_b, pid)

        abrir(porta_a, pid)
        st, saindo = chamar(porta_a, "POST", "/api/shutdown")
        conferir("fechar o Manager com perfil aberto: 'Enviando 1 perfil'", st == 200 and saindo.get("enviando") == 1, str(saindo))
        conferir("o Manager só sai depois de enviar", esperar(lambda: pa.poll() is not None))
        conferir("a trava saiu do servidor antes de sair", not trava_no_servidor(base))
        st, _ = abrir(porta_b, pid)
        conferir("o B abre o perfil com a última versão", st == 200)
        conferir("nenhum perfil foi apagado", raiz_a.exists() and arvore(raiz_a) == antes)
    finally:
        for processo in processos:
            if processo.poll() is None:
                processo.terminate()
                processo.wait(timeout=60)
    conferir("os dois Managers pararam", all(p.poll() is not None for p in processos))
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        raiz_do_repo = Path(sys.argv[1]).resolve()
        sys.exit(prova(raiz_do_repo, Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4])))
