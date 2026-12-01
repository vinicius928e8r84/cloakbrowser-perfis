import hashlib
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

    from backend import chaveiro, entrada, main, rede_privada, senha_do_mac, servidor_routes
    from backend.servidor_transporte import TransporteLocal

    arquivo = Path(os.environ["PROVA_CHAVEIRO"])
    servidor_routes.TransporteSftp = lambda *a, **k: TransporteLocal(Path(os.environ["PROVA_SERVIDOR"]))
    chaveiro.ler_senha = lambda: arquivo.read_text() if arquivo.exists() else None
    chaveiro.gravar_senha = lambda senha: arquivo.write_text(senha)
    entrada.filevault = lambda: "desligado"
    disco = Path(os.environ["PROVA_DISCO"])
    TransporteLocal.uso_do_disco = lambda self: int(disco.read_text())
    aparelho = os.environ.get("PROVA_APARELHO", "mac-de-prova")
    servidor_routes.ler_status_da_rede = lambda: {"Self": {"HostName": aparelho, "DNSName": f"{aparelho}.exemplo.ts.net."}}
    senha_do_mac.confere = lambda digitada: digitada == "senha-do-mac-de-prova"
    servidor_routes._testar = lambda pasta, status, endereco: (pasta.testar(), rede_privada.TUDO_CERTO)[1]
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
        PROVA_CHAVEIRO=str(base / f"chaveiro-{nome}.txt"),
        PROVA_DISCO=str(base / "disco-simulado.txt"),
        PROVA_PORTA=str(porta),
        PROVA_APARELHO=f"mac-{nome.lower()}",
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


def arvore(raiz):
    return {
        str(c.relative_to(raiz)): hashlib.sha256(c.read_bytes()).hexdigest()
        for c in sorted(Path(raiz).rglob("*"))
        if c.is_file()
    }


def preparar_mac(porta):
    corpo = {"endereco": "servidor-de-prova", "conta": "arquivos"}
    conferir(f"{porta}: grava o servidor", chamar(porta, "PUT", "/api/servidor", corpo)[0] == 200)
    conferir(f"{porta}: liga a opção", chamar(porta, "PUT", "/api/compartilhamento", {"ligado": True})[0] == 200)


def prova(repo, base, porta_a, porta_b):
    (base / "servidor").mkdir(parents=True, exist_ok=True)
    disco = base / "disco-simulado.txt"
    disco.write_text("40")
    pids = []
    pa = subir(repo, base, "A", porta_a)
    pb = subir(repo, base, "B", porta_b)
    pids += [pa.pid, pb.pid]
    (base / "pids.txt").write_text("\n".join(map(str, pids)))
    try:
        _, antes = chamar(porta_a, "GET", "/api/entrada")
        conferir("desligado: sem assistente nem faixa", not antes["ligado"] and not antes["abrir_sozinho"] and not antes["faixa"])
        conferir("desligado: servidor vazio", not any((base / "servidor").iterdir()))

        _, perfil = chamar(porta_a, "POST", "/api/profiles", {"name": "Perfil de prova"})
        raiz = Path(perfil["user_data_dir"])
        (raiz / "Default").mkdir(parents=True, exist_ok=True)
        (raiz / "Default" / "Cookies").write_bytes(bytes(range(256)) * 40)
        (raiz / "Local State").write_bytes(b"{}")
        antes_arquivos = arvore(raiz)

        preparar_mac(porta_a)
        _, primeira = chamar(porta_a, "GET", "/api/entrada")
        conferir("ligado: abre sozinho", primeira["abrir_sozinho"] is True)
        _, adiada = chamar(porta_a, "POST", "/api/entrada/adiar")
        conferir("agora não: fica a faixa", adiada["faixa"] is True and adiada["abrir_sozinho"] is False)
        st, sem = chamar(porta_a, "POST", "/api/entrada/concluir")
        conferir("concluir sem senha é recusado", st == 409, sem["detail"] if st == 409 else "")

        st, primeiro = chamar(porta_a, "POST", "/api/entrada/senha")
        conferir("A cria a senha (primeiro Mac)", st == 200 and primeiro == {"papel": "primeiro"}, str(primeiro))
        senha_a = (base / "chaveiro-A.txt").read_text()
        conferir("A guardou a senha no servidor e no chaveiro", (base / "servidor" / "comum" / "senha-restic").read_text() == senha_a)
        st, enviado = chamar(porta_a, "POST", f"/api/servidor/perfis/{perfil['id']}/versoes")
        conferir("A envia uma versão com o restic de verdade", st == 200, str(enviado))
        _, folha = chamar(porta_a, "GET", "/api/entrada/folha")
        conferir("a folha leva só senha, endereço e conta", sorted(folha) == ["conta", "endereco", "senha_do_restic"])

        preparar_mac(porta_b)
        conferir("B começa sem senha", not (base / "chaveiro-B.txt").exists())
        st, outro = chamar(porta_b, "POST", "/api/entrada/senha")
        conferir("B lê a senha sem digitar nada", st == 200 and outro == {"papel": "outro"}, str(outro))
        conferir("B guardou a mesma senha no chaveiro", (base / "chaveiro-B.txt").read_text() == senha_a)
        _, versoes_b = chamar(porta_b, "GET", f"/api/servidor/perfis/{perfil['id']}/versoes")
        conferir("B vê a mesma versão", [v["versao"] for v in versoes_b["versoes"]] == [enviado["versao"]])
        _, baixado = chamar(porta_b, "POST", f"/api/servidor/perfis/{perfil['id']}/baixar")
        conferir("B baixa os mesmos arquivos", arvore(baixado["pasta"]) == antes_arquivos)

        st, pronto = chamar(porta_a, "POST", "/api/entrada/concluir")
        conferir("A conclui a entrada", st == 200 and pronto["estado"] == "concluida" and not pronto["faixa"])
        _, resumo = chamar(porta_a, "GET", "/api/entrada/resumo")
        conferir(
            "tela Pronto: nome, servidor, perfis",
            resumo["servidor"]["conectado"] is True and resumo["perfis_neste_mac"] == 1 and resumo["nome_do_mac"],
            json.dumps({k: resumo[k] for k in ("nome_do_mac", "perfis_neste_mac")}),
        )
        st, _ = chamar(porta_b, "POST", "/api/entrada/concluir")
        conferir("B conclui a entrada", st == 200)
        _, situacao = chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        nomes = {m["id"]: m for m in situacao["macs"]}
        conferir("a lista tem os dois Macs, com nome e data", len(nomes) == 2 and all(m["nome"] and m["desde"] for m in nomes.values()))
        conferir("a lista marca qual é este Mac", sorted(m["este"] for m in nomes.values()) == [False, True])
        conferir("FileVault desligado aparece", situacao["filevault"] == "desligado")
        conferir("disco simulado a 40%: sem aviso", situacao["disco"] == {"percentual": 40, "aviso": None})
        disco.write_text("90")
        _, cheio = chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        conferir("disco simulado a 90%: avisa", cheio["disco"]["percentual"] == 90 and "90%" in cheio["disco"]["aviso"])
        disco.write_text("40")
        st, recusa = chamar(porta_a, "POST", "/api/compartilhamento/folha", {"senha_do_mac": "errada"})
        conferir("a folha com a senha do Mac errada é recusada", st == 403 and "senha_do_restic" not in json.dumps(recusa))
        st, folha_ok = chamar(porta_a, "POST", "/api/compartilhamento/folha", {"senha_do_mac": "senha-do-mac-de-prova"})
        conferir("a folha com a senha do Mac certa sai", st == 200 and folha_ok["senha_do_restic"] == senha_a)
        outro = next(i for i, m in nomes.items() if not m["este"])
        st, tirado = chamar(porta_a, "POST", f"/api/compartilhamento/macs/{outro}/tirar")
        conferir("Tirar um Mac marca e diz qual aparelho tirar", st == 200 and "mac-b" in tirado["instrucao"], str(tirado))
        _, depois = chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        conferir("o Mac tirado fica como fora e continua na lista", any(m["id"] == outro and m["fora"] for m in depois["macs"]))
        st, _ = chamar(porta_a, "POST", f"/api/compartilhamento/macs/{next(i for i, m in nomes.items() if m['este'])}/tirar")
        conferir("o Manager não deixa tirar o próprio Mac", st == 409)

        LIXO = bytes([255, 254]) + b" lixo"
        arquivo_senha = base / "servidor" / "comum" / "senha-restic"
        arquivo_senha.unlink()
        _, refeita = chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        conferir("senha apagada no servidor: refeita a partir do Keychain", arquivo_senha.read_text() == senha_a and refeita["senha_refeita"] is not None)
        conferir("a mensagem diz que foi refeita a partir deste Mac", "refeita a partir deste Mac" in refeita["senha_refeita"]["mensagem"])
        arquivo_senha.write_bytes(LIXO)
        chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        guardados = sorted((base / "servidor" / "comum").glob("senha-restic.estragada-*"))
        conferir("senha estragada: refeita e a estragada fica guardada com outro nome", arquivo_senha.read_text() == senha_a and any(g.read_bytes() == LIXO for g in guardados))
        st, _ = chamar(porta_a, "DELETE", "/api/compartilhamento/aviso-da-senha")
        _, limpo = chamar(porta_a, "POST", "/api/compartilhamento/conferir")
        conferir("o aviso da senha some depois de dispensado", st == 200 and limpo["senha_refeita"] is None)
        conferir("nada foi apagado no A", arvore(raiz) == antes_arquivos and chamar(porta_a, "GET", "/api/profiles")[1][0]["id"] == perfil["id"])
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
