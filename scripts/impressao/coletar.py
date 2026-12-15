from __future__ import annotations

import argparse
import json
import sys
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from .servidor import ColetorLocal

USO = (
    "Sobe uma página local que coleta tudo o que um site vê do navegador (tela, canvas, WebGL, áudio, fontes, "
    "idioma, fuso, hardware, mídia, permissões, WebRTC, IP público, cabeçalhos) e grava um hash por item. "
    "Sem --cdp, abra o endereço mostrado no navegador do perfil. Com --cdp, o endereço de depuração "
    "do navegador já aberto (http://127.0.0.1:PORTA), o comando abre a aba sozinho e a fecha no fim."
)
ESPERA_PADRAO = 90


def abrir_aba(cdp: str, url: str) -> str:
    pedido = urllib.request.Request(f"{cdp.rstrip('/')}/json/new?{urllib.parse.quote(url, safe=':/')}", method="PUT")
    with urllib.request.urlopen(pedido, timeout=10) as resposta:
        return json.load(resposta)["id"]


def fechar_aba(cdp: str, aba: str) -> None:
    try:
        urllib.request.urlopen(f"{cdp.rstrip('/')}/json/close/{aba}", timeout=10).read()
    except OSError:
        return


def coletar(rotulo: str, espera: float, cdp: str | None = None, avisar=print) -> dict | None:
    servidor = ColetorLocal(rotulo)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    aba = None
    try:
        if cdp:
            aba = abrir_aba(cdp, servidor.url)
        else:
            avisar(f"Abra no navegador do perfil: {servidor.url}")
        return servidor.esperar(espera)
    finally:
        if aba:
            fechar_aba(cdp, aba)
        servidor.shutdown()
        servidor.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=USO)
    parser.add_argument("--rotulo", required=True, help="nome desta coleta, por exemplo mac1-perfil-teste")
    parser.add_argument("--saida", type=Path, default=Path("inventarios"))
    parser.add_argument("--espera", type=float, default=ESPERA_PADRAO)
    parser.add_argument("--cdp")
    args = parser.parse_args(argv)
    resultado = coletar(args.rotulo, args.espera, args.cdp)
    if resultado is None:
        print(f"Nenhum resultado em {args.espera:.0f} s. A página abriu e terminou de coletar?", file=sys.stderr)
        return 1
    args.saida.mkdir(parents=True, exist_ok=True)
    arquivo = args.saida / f"inventario-{args.rotulo}.json"
    arquivo.write_text(json.dumps(resultado, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    for nome, item in resultado["itens"].items():
        print(f"{nome:<14} {item['hash'][:16]}{'  (informativo)' if item.get('informativo') else ''}")
    print(f"geral          {resultado['hash_geral']}\nGravado em {arquivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
