import json
import os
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

    from backend import main

    if sys.platform != "darwin":
        main.browser_mgr.vnc.validate_available = MagicMock()
        main.browser_mgr.vnc.cleanup_stale = AsyncMock()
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


def subir(repo, base, porta):
    casa = base / "casa"
    casa.mkdir(parents=True, exist_ok=True)
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("CLOAKBROWSER_")}
    ambiente.update(
        HOME=str(casa),
        USERPROFILE=str(casa),
        CLOAKBROWSER_MANAGER_DATA_DIR=str(base / "dados"),
        CLOAKBROWSER_CACHE_DIR=str(base / "cache"),
        PROVA_PORTA=str(porta),
        PYTHONPATH=str(repo),
    )
    log = open(base / "log.txt", "ab")
    processo = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), SUBIDA],
        cwd=repo,
        env=ambiente,
        stdout=log,
        stderr=log,
    )
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/status", timeout=2).read()
            return processo
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    processo.terminate()
    raise SystemExit("o Manager não subiu")


def prova(repo, base, porta):
    base.mkdir(parents=True, exist_ok=True)
    processo = subir(repo, base, porta)
    (base / "pids.txt").write_text(str(processo.pid))
    try:
        _, perfil = chamar(porta, "POST", "/api/profiles", {"name": "Perfil de prova", "locale": "pt-BR"})
        pid = perfil["id"]
        raiz = f"/api/profiles/{pid}"

        st, estado = chamar(porta, "GET", f"{raiz}/aquecimento")
        conferir("perfil novo: sem marca e sem aquecimento andando", st == 200 and estado["marca"]["dias"] == 0 and estado["andamento"] is None, str(estado)[:90])

        st, recusa = chamar(porta, "POST", "/api/profiles/inexistente/aquecer")
        conferir("perfil que não existe: recusa 404", st == 404, str(recusa))

        st, _ = chamar(porta, "PUT", raiz, {"proxy": "http://127.0.0.1:9"})
        conferir("grava um proxy que não responde no perfil", st == 200)
        st, recusa = chamar(porta, "POST", f"{raiz}/aquecer")
        conferir("proxy que não responde: não aquece e avisa", st == 409 and "proxy não respondeu" in recusa["detail"], recusa.get("detail", ""))

        st, estado = chamar(porta, "GET", f"{raiz}/aquecimento")
        conferir("depois da recusa: sem marca e nada andando", estado["marca"]["dias"] == 0 and estado["andamento"] is None)
        st, depois = chamar(porta, "GET", raiz)
        conferir("o perfil continua igual, sem comportamento humano gravado", st == 200 and not depois["humanize"] and depois["proxy"] == "http://127.0.0.1:9")

        st, parou = chamar(porta, "POST", f"{raiz}/aquecimento/parar")
        conferir("parar sem aquecimento andando não faz nada", st == 200 and parou == {"parado": False})

        sys.stdout.write("RESULTADO: tudo certo\n" if not conferir.falhou else "RESULTADO: FALHOU\n")
    finally:
        processo.terminate()
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])))
