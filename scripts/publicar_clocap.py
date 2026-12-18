from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

REPO = "aquilesneri/clocap-atualizacoes"


def preparar(versao: str, origem: Path, pasta: Path, notas: str, obrigatoria: bool) -> list[str]:
    if not re.fullmatch(r"[1-9]\d*\.\d+\.\d+(?:-teste\.[1-9]\d*)?", versao):
        raise ValueError("Use 1.2.3 ou 1.2.3-teste.1, sem o v inicial.")
    if not notas.strip() or notas.strip().startswith("[obrigatoria]"):
        raise ValueError("Informe as novidades sem marcador de obrigatoriedade.")
    tag = f"v{versao}"
    nomes = [f"CloakBrowser-Manager-{tag}-{arq}.dmg" for arq in ("universal", "arm64", "x86_64")]
    nomes.extend([f"CloakBrowser-Manager-{versao}-setup.exe", f"Clocap-{versao}-linux.tar.gz"])
    arquivos = [origem / nome for nome in nomes if (origem / nome).is_file()]
    if not arquivos or any(p.is_symlink() or not p.stat().st_size for p in arquivos):
        raise ValueError("Falta um pacote válido com o nome e a versão esperados.")
    linhas = []
    for arquivo in arquivos:
        with arquivo.open("rb") as entrada:
            soma = hashlib.file_digest(entrada, "sha256").hexdigest()
        linhas.append(f"{soma}  {arquivo.name}\n")
    somas = pasta / "SHA256SUMS"
    somas.write_text("".join(linhas), encoding="utf-8")
    texto = pasta / "notas.md"
    texto.write_text(("[obrigatoria]\n" if obrigatoria else "") + notas.strip(), encoding="utf-8")
    comando = ["gh", "release", "create", tag, "--repo", REPO, "--title", f"Clocap {versao}", "--notes-file", str(texto)]
    if "-teste." in versao:
        comando.append("--prerelease")
    return [*comando, str(somas), *map(str, arquivos)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Distribui só os pacotes do Clocap, sem enviar o código do projeto.")
    parser.add_argument("versao")
    parser.add_argument("--origem", type=Path, default=Path("dist_native"))
    parser.add_argument("--notas", type=Path, required=True)
    parser.add_argument("--obrigatoria", action="store_true")
    parser.add_argument("--publicar", action="store_true", help="Sem esta opção, apenas valida os arquivos.")
    args = parser.parse_args()
    with TemporaryDirectory() as pasta:
        comando = preparar(args.versao, args.origem.resolve(), Path(pasta), args.notas.read_text(encoding="utf-8"), args.obrigatoria)
        if args.publicar:
            subprocess.run(comando, check=True)
        else:
            parser.exit(0, "Pacotes validados. Nada publicado.\n" + (Path(pasta) / "SHA256SUMS").read_text())


if __name__ == "__main__":
    main()
