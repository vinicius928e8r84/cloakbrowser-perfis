import argparse
import json
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from scripts.freios import saida_utf8
from scripts.freios.contexto import carregar_json
from scripts.porteiro import antigos, diferenca, relatorio

PARTES = ("backend", "tela")
MEDIU = 0
ABAIXO_DO_PISO = 1
NAO_MEDIU = 2


def _argumentos(argumentos):
    leitor = argparse.ArgumentParser(prog="python -m scripts.porteiro.qualidade")
    leitor.add_argument("parte", choices=PARTES)
    leitor.add_argument("--pr", default=".", help="pasta com o checkout do head da PR")
    leitor.add_argument("--main", default="origin/main", help="commit da main contra o qual a PR é conferida")
    leitor.add_argument("--saida", default=None, help="pasta onde ficam o relatório em JSON e em Markdown")
    return leitor.parse_args(argumentos)


def _da_parte(parte, pedidos):
    da_tela = [pedido for pedido in pedidos if pedido.arquivo.startswith("frontend/")]
    return da_tela if parte == "tela" else [pedido for pedido in pedidos if pedido not in da_tela]


def _modulo(parte):
    if parte == "tela":
        from scripts.porteiro import tela
        return tela
    from scripts.porteiro import backend
    return backend


def medir(parte, pasta, main, limites, trabalho):
    head = diferenca.sha(pasta, "HEAD")
    base = diferenca.ponto_de_saida(pasta, main, head)
    parados = _da_parte(parte, antigos.comparar(pasta, base, head, limites["configuracao_de_teste"]))
    modulo = _modulo(parte)
    plano = modulo.planejar(pasta, base, head)
    resultado = modulo.conferir(pasta, plano, limites, trabalho, min(limites["bancadas"], os.cpu_count() or 1))
    resultado["pedidos"] = sorted(set(parados) | set(resultado["pedidos"]))
    return {"parte": parte, "head": head, "base": base}, resultado


def _gravar(saida, parte, cabecalho, resultado, pisos, texto):
    if saida is None:
        return
    pasta = Path(saida)
    pasta.mkdir(parents=True, exist_ok=True)
    corpo = {**cabecalho, **resultado, "pedidos": [asdict(p) for p in resultado["pedidos"]], "pisos": pisos}
    (pasta / f"qualidade-{parte}.json").write_text(json.dumps(corpo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (pasta / f"qualidade-{parte}.md").write_text(texto, encoding="utf-8")


def _resumo_do_github(texto):
    destino = os.environ.get("GITHUB_STEP_SUMMARY")
    if destino:
        with open(destino, "a", encoding="utf-8") as arquivo:
            arquivo.write(texto + "\n")


def main(argumentos=None):
    saida_utf8.configurar()
    args = _argumentos(argumentos)
    limites = carregar_json("limites.json")["qualidade"]
    pasta = Path(args.pr).resolve()
    with tempfile.TemporaryDirectory(prefix="porteiro-") as trabalho:
        try:
            cabecalho, resultado = medir(args.parte, pasta, args.main, limites, trabalho)
        except Exception as erro:
            print(f"Qualidade dos testes ({args.parte}): não deu para medir.\n{type(erro).__name__}: {erro}", file=sys.stderr)
            return NAO_MEDIU
    pisos = relatorio.pisos(resultado, limites)
    texto = relatorio.em_markdown(args.parte, resultado, pisos, limites["modo"])
    _gravar(args.saida, args.parte, cabecalho, resultado, pisos, texto)
    _resumo_do_github(texto)
    print(texto)
    return ABAIXO_DO_PISO if relatorio.veredito(pisos, limites["modo"]) == relatorio.REPROVADO else MEDIU


if __name__ == "__main__":
    sys.exit(main())
