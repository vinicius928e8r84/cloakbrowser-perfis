import argparse
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PRODUTO = re.compile(r"backend/(?!tests/)[^/]+\.py")
TESTE = re.compile(r"backend/tests/test_[^/]+\.py")


def separar(arquivos):
    produto = sorted(a for a in arquivos if PRODUTO.fullmatch(a))
    testes = sorted(a for a in arquivos if TESTE.fullmatch(a))
    return produto, testes


SEM_TESTE_COLETADO = 5


def decisao(produto, testes, codigo_na_base):
    if not produto:
        return True, "a PR não muda código de produto do backend: não há o que provar contra a base"
    if not testes:
        return False, f"a PR muda {len(produto)} arquivo(s) de produto do backend e não traz nenhum teste novo ou alterado"
    if codigo_na_base == SEM_TESTE_COLETADO:
        return False, "o pytest não achou nenhum teste da PR para rodar na base"
    if codigo_na_base == 0:
        return False, "os testes da PR passam também no código da base: nenhum deles prova a mudança"
    return True, f"os testes da PR falham no código da base (código {codigo_na_base}): provam a mudança"


def git(raiz, *args):
    return subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True, check=True).stdout.strip()


def arquivos_mudados(pr, base):
    saida = git(pr, "diff", "--no-renames", "--name-only", "--diff-filter=AM", base, "HEAD")
    return [linha for linha in saida.splitlines() if linha]


def rodar_na_base(pr, base, testes, comando):
    with tempfile.TemporaryDirectory() as pasta:
        destino = Path(pasta) / "base"
        git(pr, "worktree", "add", "--detach", str(destino), base)
        try:
            for teste in testes:
                alvo = destino / teste
                alvo.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(pr) / teste, alvo)
            return subprocess.run([*shlex.split(comando), *testes], cwd=destino, check=False).returncode
        finally:
            git(pr, "worktree", "remove", "--force", str(destino))


def main(argv):
    analise = argparse.ArgumentParser()
    analise.add_argument("--pr", required=True)
    analise.add_argument("--main", default="origin/main")
    analise.add_argument("--comando", default=f"{sys.executable} -m pytest -q")
    args = analise.parse_args(argv)
    base = git(args.pr, "merge-base", args.main, "HEAD")
    produto, testes = separar(arquivos_mudados(args.pr, base))
    codigo = rodar_na_base(args.pr, base, testes, args.comando) if produto and testes else None
    ok, mensagem = decisao(produto, testes, codigo)
    print(("✓ " if ok else "✗ ") + mensagem)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
