import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from scripts.freios import saida_utf8
from scripts.freios.github_api import Cliente, ErroDoGitHub, ler_pr
from scripts.freios.registrar_na_pr import repositorio_do_origin
from scripts.prova.lote_nota import (
    PASSOU,
    PROXIMO,
    decidir,
    exigir_a_parte_de_fora,
    ler_saida,
    montar_nota,
    prova_anterior,
    tabela,
)

RAIZ = Path(__file__).resolve().parents[2]
RAMO_DE_PROVA = re.compile(r"prova/[\w.-]+(/[\w.-]+)*")
TESTE_DO_BACKEND = re.compile(r"^backend/tests/test_[^/]*\.py$")
DESCRICAO = (
    "Prova em lote: cria um ramo a partir da origin/main, mescla o head exato de cada PR (a que conflita fica para o "
    "próximo lote), roda os testes que cada PR mudou e UMA prova real na árvore do lote, e publica o resultado em "
    "cada PR, no head dela, pelo registrador (scripts.freios.registrar_na_pr). Sem --publicar é um ensaio."
)


def ler_argumentos(argv):
    analisador = argparse.ArgumentParser(prog="python -m scripts.prova.prova_em_lote", description=DESCRICAO)
    analisador.add_argument("--prs", required=True, help="números das PRs, separados por vírgula: 137,139,140")
    analisador.add_argument("--prova", required=True, help="roteiro da prova: python <roteiro> <árvore do lote> <pasta>")
    analisador.add_argument("--pasta", help="pasta nova para a árvore, o ambiente e os registros")
    analisador.add_argument("--ramo", help="ramo novo do lote, sempre em prova/; padrão prova/lote-<prs>-<data-hora>")
    analisador.add_argument("--python", help="Python com as dependências do backend; sem ele, cria um venv na pasta")
    analisador.add_argument("--nice", type=int, default=10, help="prioridade dos testes e da prova (nice -n)")
    analisador.add_argument("--limite", type=int, default=3600, help="segundos que a prova pode levar")
    analisador.add_argument("--repo", help="<dono/repo>; padrão: o do origin")
    analisador.add_argument("--publicar", action="store_true", help="envia o ramo do lote e publica em cada PR")
    analisador.add_argument(
        "--sem-prova-anterior", default="", help="PRs cuja prova já escrita no corpo não vale (ex.: copiada de outro head)"
    )
    args = analisador.parse_args(argv)
    if args.ramo is not None and not RAMO_DE_PROVA.fullmatch(args.ramo):
        analisador.error("--ramo tem de ser um ramo novo dentro de prova/ (ex.: prova/lote-136-137)")
    args.numeros = numeros(args.prs)
    args.sem_anterior = set(numeros(args.sem_prova_anterior))
    return args


def numeros(texto):
    return [int(n) for n in re.split(r"[,\s]+", texto.strip()) if n]


def git(pasta, *args, check=True):
    feito = subprocess.run(["git", *args], cwd=pasta, capture_output=True, text=True, check=False)
    if check and feito.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {feito.stderr.strip()}")
    return feito


def buscar(raiz, numeros):
    refs = ["+refs/heads/main:refs/remotes/origin/main", *(f"+refs/pull/{n}/head:refs/prova-lote/{n}" for n in numeros)]
    git(raiz, "fetch", "-q", "origin", *refs)
    return git(raiz, "rev-parse", "origin/main").stdout.strip()


def mesclar(arvore, numero, head):
    feito = git(arvore, "merge", "--no-ff", "-m", f"Lote: PR #{numero} no head {head}", head, check=False)
    if feito.returncode == 0:
        return None
    conflitos = git(arvore, "diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
    git(arvore, "merge", "--abort", check=False)
    return f"conflita com o lote em {', '.join(conflitos) or feito.stderr.strip()[:200]}"


def nome_do_ramo(args):
    return args.ramo or f"prova/lote-{'-'.join(map(str, args.numeros))}-{time.strftime('%Y%m%d-%H%M%S')}"


def montar_lote(raiz, args, github, arvore, ramo):
    base = buscar(raiz, args.numeros)
    if git(raiz, "ls-remote", "origin", f"refs/heads/{ramo}").stdout.strip():
        raise RuntimeError(f"o ramo {ramo} já existe no origin; a prova em lote só envia ramo novo (use outro --ramo)")
    git(raiz, "worktree", "add", "-q", "-b", ramo, str(arvore), base)
    itens, dados = [], {}
    for numero in args.numeros:
        dados[numero] = github.pr(numero)
        head = dados[numero]["head"]
        item = {"pr": numero, "head": head, "resultado": None, "motivo": ""}
        buscado = git(raiz, "rev-parse", f"refs/prova-lote/{numero}", check=False).stdout.strip()
        conflito = None if buscado == head else f"o GitHub diz o head {head}, e o origin trouxe {buscado}"
        conflito = conflito or mesclar(arvore, numero, head)
        if conflito:
            item.update(resultado=PROXIMO, motivo=conflito)
        itens.append(item)
    lote = git(arvore, "rev-parse", "HEAD").stdout.strip()
    return {"base": base, "ramo": ramo, "arvore": arvore, "lote": lote, "prs": itens}, dados


def preparar_python(args, pasta, arvore):
    python = args.python
    if not python:
        venv = pasta / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        python = str(venv / "bin" / "python")
        pedido = [python, "-m", "pip", "install", "-q", "-r", "backend/requirements.txt", "pytest", "pytest-asyncio"]
        subprocess.run(pedido, cwd=arvore, check=True)
    if (arvore / "scripts" / "baixar_restic.py").exists() and not (arvore / "build_restic" / "restic").exists():
        subprocess.run([python, "-m", "scripts.baixar_restic", "build_restic"], cwd=arvore, check=True)
    return python


def gentil(args, comando):
    return ["nice", "-n", str(args.nice), *comando]


def rodar_testes(args, python, arvore, pasta, numero, arquivos):
    testes = [a for a in arquivos if TESTE_DO_BACKEND.match(a) and (arvore / a).exists()]
    if not testes:
        return None
    comando = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", *testes]
    feito = subprocess.run(gentil(args, comando), cwd=arvore, capture_output=True, text=True, check=False)
    (pasta / f"testes-{numero}.txt").write_text(feito.stdout + feito.stderr)
    ultimas = [linha for linha in feito.stdout.splitlines() if linha.strip()]
    resumo = ultimas[-1].strip("= ") if ultimas else f"pytest saiu com {feito.returncode}"
    return {"ok": feito.returncode == 0, "resumo": resumo, "comando": "pytest -q " + " ".join(testes)}


def rodar_prova(args, python, lote, pasta, no_lote):
    restic = lote["arvore"] / "build_restic" / "restic"
    ambiente = {
        **os.environ,
        "LOTE_PRS": ",".join(str(item["pr"]) for item in no_lote),
        "LOTE_HEADS": ",".join(f"{item['pr']}={item['head']}" for item in no_lote),
        "LOTE_PASTA": str(pasta),
    }
    if restic.exists():
        ambiente["PROVA_RESTIC"] = str(restic)
    comando = gentil(args, [python, str(Path(args.prova).resolve()), str(lote["arvore"]), str(pasta / "prova")])
    try:
        feito = subprocess.run(
            comando, cwd=lote["arvore"], env=ambiente, capture_output=True, text=True, timeout=args.limite, check=False
        )
        texto = feito.stdout + feito.stderr
    except subprocess.TimeoutExpired as erro:
        texto = (erro.stdout or b"").decode(errors="replace") + f"\na prova passou de {args.limite} s e foi parada\n"
    (pasta / "prova.txt").write_text(texto)
    return ler_saida(texto)


def comando_da_nota(args, raiz):
    prova = Path(args.prova).resolve()
    nome = prova.relative_to(raiz).as_posix() if prova.is_relative_to(raiz) else prova.name
    return f"python -m scripts.prova.prova_em_lote --prs {','.join(map(str, args.numeros))} --prova {nome}"


def conferir_heads(github, itens, dados):
    for item in itens:
        if item["resultado"] == PROXIMO:
            continue
        dados[item["pr"]] = github.pr(item["pr"])
        agora = dados[item["pr"]]["head"]
        if agora != item["head"]:
            item.update(resultado=PROXIMO, motivo=f"o head mudou para {agora} durante o lote; nada foi publicado")


def publicar(github, lote, saida, dados, pasta, args):
    enviar = args.publicar
    validos = [item for item in lote["prs"] if item["resultado"] != PROXIMO]
    anteriores = {}
    for item in validos:
        corpo = "" if item["pr"] in args.sem_anterior else dados[item["pr"]].get("corpo", "")
        anteriores[item["pr"]] = prova_anterior(corpo, item["head"])
        exigir_a_parte_de_fora(item, saida, anteriores[item["pr"]])
    for item in validos:
        anterior = anteriores[item["pr"]]
        nota = montar_nota(item, lote, saida, anterior)
        (pasta / f"nota-{item['pr']}.md").write_text(nota)
        if enviar:
            cobertura = "total" if item["resultado"] == PASSOU else "parcial"
            ok, texto = github.publicar(item["pr"], item["head"], cobertura, nota)
            item["publicado"] = ok
            (pasta / f"publicar-{item['pr']}.txt").write_text(texto)


def executar(args, github, raiz=RAIZ):
    pasta = Path(args.pasta or tempfile.mkdtemp(prefix="prova-em-lote-")).resolve()
    pasta.mkdir(parents=True, exist_ok=True)
    arvore = pasta / "arvore"
    try:
        lote, dados = montar_lote(raiz, args, github, arvore, nome_do_ramo(args))
        lote["comando"] = comando_da_nota(args, raiz)
        python = preparar_python(args, pasta, lote["arvore"])
        no_lote = [item for item in lote["prs"] if item["resultado"] is None]
        for item in no_lote:
            item["testes"] = rodar_testes(args, python, lote["arvore"], pasta, item["pr"], dados[item["pr"]]["arquivos"])
        saida = rodar_prova(args, python, lote, pasta, no_lote)
        for item in no_lote:
            item["resultado"], item["motivo"] = decidir(item["pr"], item["testes"], saida)
        if args.publicar:
            git(raiz, "push", "-q", "origin", f"{lote['lote']}:refs/heads/{lote['ramo']}")
            conferir_heads(github, lote["prs"], dados)
        publicar(github, lote, saida, dados, pasta, args)
    finally:
        git(raiz, "worktree", "remove", "--force", str(arvore), check=False)
    resultado = {k: v for k, v in lote.items() if k != "arvore"}
    (pasta / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2))
    (pasta / "resultado.md").write_text(f"Lote {lote['lote']} (ramo {lote['ramo']})\n\n{tabela(lote['prs'])}\n")
    return resultado


class GitHubDeVerdade:
    def __init__(self, repo, raiz=RAIZ):
        self.repo = repo
        self.raiz = raiz
        self.cliente = Cliente({**os.environ, "GITHUB_REPOSITORY": repo})

    def pr(self, numero):
        dados = ler_pr(self.cliente, numero)
        return {"head": dados["head"], "arquivos": dados["arquivos"], "corpo": dados["corpo"]}

    def publicar(self, numero, head, cobertura, nota):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as arquivo:
            arquivo.write(nota)
        comando = [
            sys.executable, "-m", "scripts.freios.registrar_na_pr", "prova", "--pr", str(numero), "--head", head,
            "--cobertura", cobertura, "--nota", arquivo.name, "--repo", self.repo, "--publicar",
        ]
        feito = subprocess.run(comando, cwd=self.raiz, capture_output=True, text=True, check=False)
        Path(arquivo.name).unlink(missing_ok=True)
        texto = feito.stdout + feito.stderr
        return "Publicado;" in texto, texto


def main(argv):
    args = ler_argumentos(argv)
    repo = args.repo or repositorio_do_origin()
    if not repo:
        sys.stdout.write("não sei qual é o repositório: passe --repo <dono/repo>\n")
        return 2
    try:
        resultado = executar(args, GitHubDeVerdade(repo))
    except (ErroDoGitHub, RuntimeError, subprocess.CalledProcessError) as erro:
        sys.stdout.write(f"✗ {erro}\n")
        return 2
    sys.stdout.write(f"Lote {resultado['lote']} (ramo {resultado['ramo']})\n\n{tabela(resultado['prs'])}\n")
    return 0 if all(item["resultado"] == PASSOU for item in resultado["prs"]) else 1


if __name__ == "__main__":
    saida_utf8.configurar()
    sys.exit(main(sys.argv[1:]))
