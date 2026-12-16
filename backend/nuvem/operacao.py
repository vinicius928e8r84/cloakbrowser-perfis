import argparse
from datetime import date, datetime, timezone
from getpass import getpass
from pathlib import Path
import os
import sqlite3
import tempfile

from .. import pessoas
from .banco import configurado, evento
from .privado import definir, Plano

BLOCO = 1024 * 1024


def verificar(c):
    if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or c.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Banco inconsistente.")


def copiar(db):
    pasta = db.pasta / "copias"
    pasta.mkdir(mode=0o700, exist_ok=True)
    data = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    destino = pasta / (data + ".clobak")
    with tempfile.TemporaryDirectory(dir=pasta) as tmp:
        base = Path(tmp) / "snapshot"
        copia = sqlite3.connect(base)
        try:
            with db.abrir() as c:
                c.backup(copia)
            verificar(copia)
        finally:
            copia.close()
        parcial = Path(tmp) / "arquivo"
        with base.open("rb") as entrada, parcial.open("xb") as saida:
            uid = os.urandom(16).hex()
            saida.write(uid.encode())
            i = 0
            while True:
                parte = entrada.read(BLOCO)
                dado = db.cifrar(parte, f"backup/{uid}/{i}")
                saida.write(len(dado).to_bytes(4, "big") + dado)
                if not parte:
                    break
                i += 1
        with tempfile.TemporaryFile(dir=tmp) as prova, base.open("rb") as original:
            decodificar(db, parcial, prova)
            prova.seek(0)
            while parte := original.read(BLOCO):
                if prova.read(len(parte)) != parte:
                    raise ValueError("A conferência da cópia falhou.")
        parcial.rename(destino)
    with db.abrir() as c:
        evento(c, None, "backup verificado", destino.name)
    return destino


def decodificar(db, arquivo, saida):
    with arquivo.open("rb") as entrada:
        uid = entrada.read(32).decode()
        i = 0
        while True:
            tamanho = int.from_bytes(entrada.read(4), "big")
            if not 28 <= tamanho <= BLOCO + 28:
                raise ValueError("Backup incompleto.")
            dado = db.decifrar(entrada.read(tamanho), f"backup/{uid}/{i}")
            if not dado:
                if entrada.read(1):
                    raise ValueError("Há dados após o fim do backup.")
                break
            saida.write(dado)
            i += 1


def restaurar(db, arquivo, pasta):
    pasta.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=pasta) as tmp:
        base = Path(tmp) / "restaurado"
        with base.open("xb") as f:
            decodificar(db, arquivo, f)
        c = sqlite3.connect(base)
        try:
            verificar(c)
            db.decifrar(c.execute("SELECT chave FROM selo").fetchone()[0], "clocap")
            with c:
                c.execute("UPDATE sessions SET revogada_em=datetime('now') WHERE revogada_em IS NULL")
                c.execute("UPDATE fichas SET sessao=NULL,reserva=NULL,vence=NULL")
                evento(c, None, "restaurado")
        finally:
            c.close()
        base.rename(pasta / db.arquivo.name)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True, dest="acao")
    conta = sub.add_parser("criar")
    planos = ["essencial", "plus", "pro"]
    conta.add_argument("plano", choices=planos)
    ajuste = sub.add_parser("assinatura")
    ajuste.add_argument("plano", choices=planos)
    ajuste.add_argument("estado", choices=["ativa", "suspensa"])
    prazo = ajuste.add_mutually_exclusive_group(required=True)
    prazo.add_argument("--ate", type=date.fromisoformat)
    prazo.add_argument("--sem-vencimento", action="store_true")
    sub.add_parser("backup")
    restauracao = sub.add_parser("restaurar")
    restauracao.add_argument("copia", type=Path)
    restauracao.add_argument("nova_pasta", type=Path)
    args = parser.parse_args()
    db = configurado()
    if args.acao == "backup":
        copiar(db)
    elif args.acao == "restaurar":
        restaurar(db, args.copia, args.nova_pasta)
    elif args.acao == "assinatura":
        with db.abrir() as c:
            p = pessoas.por_email(c, getpass("E-mail da conta: "))
        if not p or p["papel"] not in ("admin", "plus", "essencial"):
            parser.error("Conta de cliente indisponível.")
        if input("Alterar o plano e encerrar as sessões? Digite CONFIRMAR: ") != "CONFIRMAR":
            parser.error("Nenhuma mudança aplicada.")
        definir(db, p["id"], Plano(plano=args.plano, ate=args.ate, ativo=args.estado == "ativa"))
    else:
        nome = input("Nome de exibição: ")
        email = getpass("E-mail: ")
        senha = getpass("Senha: ")
        if not senha or senha != getpass("Repita a senha: ") or len(senha) > 200:
            parser.error("Confira a senha e a confirmação.")
        with db.abrir() as c:
            p = pessoas.criar(c, nome, email, "admin" if args.plano == "pro" else args.plano, senha)
            evento(c, p["id"], "criação de conta")


if __name__ == "__main__":
    main()
