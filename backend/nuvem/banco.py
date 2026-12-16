from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .. import crm_banco, planos

DDL = """
CREATE TABLE IF NOT EXISTS tentativas(chave TEXT NOT NULL, instante INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS assinaturas(
 pessoa TEXT PRIMARY KEY REFERENCES people, ate TEXT);
CREATE TABLE IF NOT EXISTS dispositivos(
 sessao TEXT PRIMARY KEY REFERENCES sessions, privado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS via_sessao(
 sessao TEXT PRIMARY KEY REFERENCES sessions, via TEXT NOT NULL, manter INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS preferencia_conexao(
 pessoa TEXT PRIMARY KEY REFERENCES people, via TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS troca_conexao(
 sessao TEXT PRIMARY KEY REFERENCES sessions, resumo TEXT UNIQUE NOT NULL, destino TEXT NOT NULL, vence INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS grupos(
 id TEXT PRIMARY KEY, dono TEXT NOT NULL REFERENCES people, nome TEXT NOT NULL,
 UNIQUE(dono,nome));
CREATE TABLE IF NOT EXISTS membros(
 grupo TEXT REFERENCES grupos, pessoa TEXT REFERENCES people,
 nivel TEXT NOT NULL CHECK(nivel IN ('ver','editar')), PRIMARY KEY(grupo,pessoa));
CREATE TABLE IF NOT EXISTS fichas(
 id TEXT PRIMARY KEY, dono TEXT NOT NULL REFERENCES people, grupo TEXT REFERENCES grupos,
 atual INTEGER NOT NULL DEFAULT 0, sessao TEXT REFERENCES sessions, reserva TEXT, vence INTEGER);
CREATE TABLE IF NOT EXISTS pacotes(
 id TEXT PRIMARY KEY, ficha TEXT NOT NULL REFERENCES fichas, dados BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS versoes(
 ficha TEXT NOT NULL REFERENCES fichas, numero INTEGER NOT NULL, autor TEXT NOT NULL REFERENCES people,
 quando TEXT NOT NULL, dados BLOB NOT NULL, pacote TEXT REFERENCES pacotes,
 PRIMARY KEY(ficha,numero));
CREATE TABLE IF NOT EXISTS eventos(
 data TEXT NOT NULL, pessoa TEXT, acao TEXT NOT NULL, alvo TEXT);
CREATE TABLE IF NOT EXISTS selo(chave BLOB PRIMARY KEY);
CREATE INDEX IF NOT EXISTS idx_fichas_dono ON fichas(dono);
CREATE INDEX IF NOT EXISTS idx_membro_pessoa ON membros(pessoa);
CREATE INDEX IF NOT EXISTS idx_pacote_ficha ON pacotes(ficha);
"""


def agora():
    return datetime.now(timezone.utc).isoformat()


def identificador():
    return str(uuid.uuid4())


def evento(conn, pessoa, acao, alvo=None):
    conn.execute("INSERT INTO eventos VALUES (?,?,?,?)", (agora(), pessoa, acao, alvo))


PAPEIS_WEB = {"fundador": "pro", "admin": "pro", "plus": "plus", "essencial": "essencial"}


def limites(pessoa):
    nome = pessoa["papel"]
    return {"nome": nome, **planos.LIMITES[nome]}


class Banco:
    def __init__(self, diretorio, caminho):
        self.pasta = Path(diretorio).resolve()
        chave = Path(caminho).resolve()
        if chave.is_relative_to(self.pasta) or chave.stat().st_mode & 0o077:
            raise RuntimeError("Use uma chave fora dos dados, acessível apenas ao serviço.")
        self.cifra = AESGCM(chave.read_bytes())
        self.pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.arquivo = self.pasta / "nuvem.sqlite3"
        with self.abrir() as c:
            c.execute("PRAGMA journal_mode=WAL")
            crm_banco.criar_tabelas_crm(c)
            c.executescript(DDL)
            c.execute("BEGIN IMMEDIATE")
            marca = c.execute("SELECT chave FROM selo").fetchone()
            if marca:
                self.decifrar(marca[0], "clocap")
            else:
                c.execute("INSERT INTO selo VALUES (?)", (self.cifrar(b"v1", "clocap"),))

    @contextmanager
    def abrir(self):
        conn = sqlite3.connect(self.arquivo, timeout=10, check_same_thread=False)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def cifrar(self, dados, contexto):
        nonce = os.urandom(12)
        return nonce + self.cifra.encrypt(nonce, dados, contexto.encode())

    def decifrar(self, dados, contexto):
        return self.cifra.decrypt(dados[:12], dados[12:], contexto.encode())


def configurado():
    return Banco(os.environ["NUVEM_DADOS"], os.environ["NUVEM_CHAVE"])
