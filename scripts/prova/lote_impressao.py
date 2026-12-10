import dataclasses
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

NAVEGADOR = "--navegador"
SEM_REDE = "?ip=http://127.0.0.1:9/"
FORA = (
    "Dois Macs: o mesmo perfil aberto no CloakBrowser de verdade em dois Macs, com inventário igual "
    "(Macs fora do lote; a prova antiga do corpo foi copiada de outro head e não vale)",
    "Rede: IP público e DNS iguais pelo proxy do perfil; falta o arquivo de proxy de teste do dono",
)


def trecho_136(a, b, raiz, ferramentas, arvore, pasta, b_entrou):
    chamar, conferir, entrar = ferramentas
    st, perfil = chamar(a, "POST", "/api/profiles", {"name": "Densidade do lote", "device_scale_factor": 2})
    conferir(136, "o Mac A cria um perfil com densidade 2", st == 201 and perfil.get("device_scale_factor") == 2, str(st))
    st, comum = chamar(a, "POST", "/api/profiles", {"name": "Densidade padrão"})
    ok = st == 201 and comum.get("device_scale_factor") == 1 and comum.get("origin_os") == "linux"
    conferir(136, "um perfil novo deste Linux nasce com densidade 1 (só perfil de macOS nasce com 2)", ok, str(comum.get("device_scale_factor")))
    if st != 201 or not perfil.get("id"):
        return
    no_servidor = raiz / "comum" / "catalogo" / f"{perfil['id']}.json"
    ok = no_servidor.is_file() and '"device_scale_factor": 2' in no_servidor.read_text().replace("2.0", "2")
    conferir(136, "o catálogo no servidor SFTP de teste leva a densidade 2", ok)
    if not b_entrou:
        conferir(136, "o Mac B entra como outro Mac", entrar(b, "outro"))
    conferir(136, "o Mac B confere o catálogo", chamar(b, "POST", "/api/catalogo/conferir")[0] == 200)
    st, visto = chamar(b, "GET", f"/api/profiles/{perfil['id']}")
    conferir(136, "o Mac B recebe o perfil com densidade 2", st == 200 and visto.get("device_scale_factor") == 2, str(visto.get("device_scale_factor")))
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "perfil-do-mac-b.json").write_text(json.dumps(visto))
    variaveis = {**os.environ, "PYTHONPATH": str(arvore)}
    sys.stdout.flush()
    feito = subprocess.run([sys.executable, __file__, NAVEGADOR, str(pasta)], cwd=arvore, env=variaveis, check=False)
    conferir(136, "o passo do navegador chegou ao fim", feito.returncode == 0)
    for linha in FORA:
        sys.stdout.write(f"FORA   [#136] {linha}\n")


def marcar(rotulo, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} [#136] {rotulo} {extra}".rstrip() + "\n")
    sys.stdout.flush()
    marcar.falhou = marcar.falhou or not ok


marcar.falhou = False


def coletar(playwright, rotulo, argumentos, script):
    from scripts.impressao.servidor import ColetorLocal

    coletor = ColetorLocal(rotulo)
    threading.Thread(target=coletor.serve_forever, daemon=True).start()
    navegador = playwright.chromium.launch(channel="chromium-headless-shell", args=["--no-sandbox", *argumentos])
    try:
        contexto = navegador.new_context(no_viewport=True)
        contexto.add_init_script(script)
        pagina = contexto.new_page()
        pagina.goto(coletor.url + SEM_REDE)
        pagina.wait_for_selector("body[data-pronto]", state="attached", timeout=60000)
        return coletor.esperar(10)
    finally:
        navegador.close()
        coletor.shutdown()
        coletor.server_close()


def comparar(pasta, a, b):
    caminhos = []
    for inventario in (a, b):
        caminho = pasta / f"inventario-{inventario['rotulo']}.json"
        caminho.write_text(json.dumps(inventario, ensure_ascii=False))
        caminhos.append(str(caminho))
    feito = subprocess.run(
        [sys.executable, "-m", "scripts.impressao.comparar", *caminhos], capture_output=True, text=True, check=False
    )
    return feito.returncode, feito.stdout.strip().splitlines()[-1] if feito.stdout.strip() else feito.stderr[-200:]


def tela(inventario):
    valor = inventario["itens"]["tela"]["valor"]
    return valor.get("devicePixelRatio"), valor.get("colorDepth"), valor.get("pixelDepth")


def navegador(pasta):
    from playwright.sync_api import sync_playwright

    from backend.argumentos_do_navegador import fingerprint_args
    from backend.runtime import RuntimeConfig
    from backend.tela_fixa import script_da_tela

    mac = RuntimeConfig("macos", "native", "native-window", pasta / "dados")
    recebido = json.loads((pasta / "perfil-do-mac-b.json").read_text())
    do_mac = {**recebido, "origin_os": "macos"}
    do_windows = {"origin_os": "windows"}
    argumentos = [x for x in fingerprint_args(do_mac, mac) if x.startswith("--force-device-scale-factor")]
    marcar("num Mac, o perfil recebido pelo Mac B abre com --force-device-scale-factor=2", argumentos == ["--force-device-scale-factor=2"], str(argumentos))
    vnc = fingerprint_args(do_mac, dataclasses.replace(mac, viewer_mode="vnc"))
    marcar("no Docker com VNC a densidade não é forçada", not [x for x in vnc if "scale-factor" in x])
    script_mac = script_da_tela(do_mac, mac)
    script_win = script_da_tela(do_windows, mac)
    marcar("no Docker com VNC a profundidade de cor não é fixada", script_da_tela(do_mac, dataclasses.replace(mac, viewer_mode="vnc")) is None)
    args_win = [x for x in fingerprint_args(do_windows, mac) if x.startswith("--force-device-scale-factor")]
    with sync_playwright() as playwright:
        um = coletar(playwright, "abertura-1", argumentos, script_mac)
        dois = coletar(playwright, "abertura-2", argumentos, script_mac)
        windows = coletar(playwright, "windows", args_win, script_win)
    if not (um and dois and windows):
        marcar("a página local de inventário respondeu nas três aberturas do Chromium headless", False)
        return
    marcar("o site vê densidade 2 e profundidade de cor 30 no perfil de macOS", tela(um) == (2, 30, 30), str(tela(um)))
    codigo, ultima = comparar(pasta, um, dois)
    marcar("abrir o mesmo perfil duas vezes: comparar sai 0 com DIFF ZERADO", codigo == 0 and "DIFF ZERADO" in ultima, ultima)
    marcar("o perfil de Windows abre com densidade 1 e profundidade 24", tela(windows) == (1, 24, 24), str(tela(windows)))
    codigo, ultima = comparar(pasta, um, windows)
    marcar("macOS contra Windows: comparar sai 1 e aponta a tela", codigo == 1 and "tela" in ultima, ultima)


if __name__ == "__main__" and sys.argv[1:2] == [NAVEGADOR]:
    navegador(Path(sys.argv[2]))
    sys.exit(1 if marcar.falhou else 0)
