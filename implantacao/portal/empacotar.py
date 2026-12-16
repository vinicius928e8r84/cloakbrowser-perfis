from pathlib import Path
import hashlib
import shutil
import subprocess
import tarfile
import tempfile
import sys

RAIZ = Path(__file__).resolve().parents[2]
IMPLANTACAO = Path(__file__).resolve().parent


def soma(arq):
    return hashlib.sha256(arq.read_bytes()).hexdigest()


def montar(destino):
    destino = Path(destino).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent) as tmp:
        base = Path(tmp) / "clocap-portal"
        site = base / "site"
        front = RAIZ / "frontend"
        subprocess.run(["./node_modules/.bin/tsc", "--noEmit", "-p", "portal"], cwd=front, check=True)
        subprocess.run(["./node_modules/.bin/vite", "build", "portal", "--config", "portal/vite.config.ts",
                        "--outDir", str(site)], cwd=front, check=True)
        shutil.copyfile(front / "src/styles/fonts/LICENSE.txt", site / "Inter-LICENSE.txt")
        modulo = base / "backend/nuvem"
        modulo.mkdir(parents=True)
        for nome in ("__init__", "pessoas", "pessoas_senha", "crm_banco", "crm_erros", "planos", "sessoes"):
            shutil.copyfile(RAIZ / "backend" / (nome + ".py"), base / "backend" / (nome + ".py"))
        for nome in ("__init__", "app", "banco", "conexao", "contas", "grupos", "operacao", "perfis", "privado"):
            shutil.copyfile(RAIZ / "backend/nuvem" / (nome + ".py"), modulo / (nome + ".py"))
        for nome in ("instalar.sh", "operar.sh", "clocap-copia.service", "clocap-copia.timer",
                     "clocap-portal@.service", "Caddyfile.clocap", "requirements.txt", "GUIA.md"):
            shutil.copy(IMPLANTACAO / nome, base / nome)
        linhas = [f"{soma(p)}  {p.relative_to(base)}\n" for p in sorted(base.rglob("*")) if p.is_file()]
        (base / "SHA256SUMS").write_text("".join(linhas))
        with tarfile.open(destino, "x:gz") as pacote:
            pacote.add(base, arcname=base.name)
        destino.with_name(destino.name + ".sha256").write_text(f"{soma(destino)}  {destino.name}\n")


if __name__ == "__main__":
    montar(sys.argv[1])
