import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SUBIDA = "--servir"
URL = "/api/aquecimento/listas"


def servir():
    from unittest.mock import AsyncMock, MagicMock

    import uvicorn

    from backend import main, servidor_routes
    from backend.servidor_transporte import ErroDeTransporte, TransporteLocal

    class ServidorQueCai(TransporteLocal):
        def _caminho(self, relativo):
            if (self.raiz.parent / "fora-do-ar").exists():
                raise ErroDeTransporte("servidor fora do ar")
            return super()._caminho(relativo)

    servidor_routes.TransporteSftp = lambda *a, **k: ServidorQueCai(Path(os.environ["PROVA_SERVIDOR"]))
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
        PYTHONPATH=str(repo),
    )
    log = open(base / f"log-{nome}.txt", "ab")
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
    raise SystemExit(f"o Manager {nome} não subiu")


def preparar_mac(porta, nome):
    conferir(f"{nome}: nome do Mac", chamar(porta, "PUT", "/api/settings", {"mac_name": nome})[0] == 200)
    corpo = {"endereco": "servidor-de-prova", "conta": "arquivos"}
    conferir(f"{nome}: grava o servidor", chamar(porta, "PUT", "/api/servidor", corpo)[0] == 200)
    conferir(f"{nome}: liga a opção", chamar(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200)


def lista(sites):
    return {"geral": {"sites": [{"texto": t, "tipo": "notícias"} for t in sites], "buscas": []}}


def versoes_no_servidor(base):
    pasta = base / "servidor" / "comum" / "aquecimento"
    return sorted(p.name for p in pasta.iterdir()) if pasta.exists() else []


def prova(repo, base, porta_a, porta_b):
    (base / "servidor").mkdir(parents=True, exist_ok=True)
    pa = subir(repo, base, "Mac A", porta_a)
    pb = subir(repo, base, "Mac B", porta_b)
    (base / "pids.txt").write_text(f"{pa.pid}\n{pb.pid}")
    try:
        _, antes = chamar(porta_a, "GET", URL)
        conferir("desligado: sem lista e sem tocar no servidor", antes["estado"] == "desligado" and not versoes_no_servidor(base))
        st, recusa = chamar(porta_a, "PUT", URL, {"versao": 0, "listas": lista(["a.com"])})
        conferir("desligado: salvar é recusado", st == 409, recusa.get("detail", ""))

        preparar_mac(porta_a, "Mac A")
        preparar_mac(porta_b, "Mac B")
        _, primeira = chamar(porta_a, "GET", URL)
        conferir("A abre e grava as sugestões como versão 1", primeira["estado"] == "ok" and primeira["versao"] == 1 and primeira["mac"] == "Mac A")
        listas = primeira["listas"]
        conferir(
            "a versão 1 traz a geral e os nove países, com 60 sites e 100 buscas cada",
            sorted(listas) == sorted(["geral", "us", "br", "gb", "ca", "pt", "de", "fr", "es", "mx"])
            and all(len(v["sites"]) == 60 and len(v["buscas"]) == 100 for v in listas.values()),
            str({k: (len(v["sites"]), len(v["buscas"])) for k, v in listas.items()})[:60],
        )
        _, tela_de_b = chamar(porta_b, "GET", URL)
        conferir("B lê a versão 1 do A, sem gravar outra", tela_de_b["versao"] == 1 and tela_de_b["mac"] == "Mac A" and versoes_no_servidor(base) == ["v000001"])

        st, salvou = chamar(porta_a, "PUT", URL, {"versao": 1, "listas": lista(["uol.com.br"])})
        conferir("A salva a versão 2", st == 200 and salvou["versao"] == 2, str(salvou)[:80])
        st, velha = chamar(porta_b, "PUT", URL, {"versao": tela_de_b["versao"], "listas": lista(["bbc.com/news"])})
        conferir("B salvando sobre tela velha é recusado", st == 409 and "Mac A mudou as listas às" in velha["detail"], velha.get("detail", ""))
        conferir("nada se perdeu no servidor", versoes_no_servidor(base) == ["v000001", "v000002"])
        _, vista_b = chamar(porta_b, "GET", URL)
        conferir("B vê a lista do A na conferência seguinte", vista_b["versao"] == 2 and vista_b["listas"] == lista(["uol.com.br"]))
        st, depois = chamar(porta_b, "PUT", URL, {"versao": 2, "listas": lista(["uol.com.br", "bbc.com/news"])})
        conferir("B salva depois de recarregar", st == 200 and depois["versao"] == 3)

        (base / "fora-do-ar").write_text("")
        _, sem = chamar(porta_a, "GET", URL)
        conferir(
            "sem servidor: última cópia só para ler, com data",
            sem["estado"] == "sem_servidor" and sem["somente_leitura"] and sem["copiada_em"] and sem["versao"] == 2,
        )
        st, nao = chamar(porta_a, "PUT", URL, {"versao": 2, "listas": lista(["x.com"])})
        conferir("sem servidor: salvar é recusado", st == 502 and "as listas não foram salvas" in nao["detail"], nao.get("detail", ""))
        (base / "fora-do-ar").unlink()
        conferir("o servidor voltou com as três versões", versoes_no_servidor(base) == ["v000001", "v000002", "v000003"])
    finally:
        for processo in (pa, pb):
            processo.terminate()
            processo.wait(timeout=30)
    conferir("os dois Managers pararam", pa.poll() is not None and pb.poll() is not None)
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    if sys.argv[1:] == [SUBIDA]:
        servir()
    else:
        raiz_do_repo = Path(sys.argv[1]).resolve()
        sys.exit(prova(raiz_do_repo, Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4])))
