from __future__ import annotations

import datetime
import re
import sqlite3
import uuid

from . import pessoas_senha, sessoes
from .crm_erros import Conflito, Invalido, NaoEncontrado

PAPEIS = ("fundador", "admin", "operador", "leitor")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TAMANHO_DO_NOME = 120
_TAMANHO_DO_EMAIL = 254


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def normalizar_email(email: str | None) -> str:
    valor = (email or "").strip().lower()
    if not valor or len(valor) > _TAMANHO_DO_EMAIL or not _EMAIL.match(valor):
        raise Invalido("Informe um e-mail válido.")
    return valor


def _validar_nome(nome: str | None) -> str:
    valor = (nome or "").strip()
    if not valor or len(valor) > _TAMANHO_DO_NOME:
        raise Invalido(f"O nome precisa de 1 a {_TAMANHO_DO_NOME} caracteres.")
    return valor


def _validar_papel(papel: str | None) -> str:
    if papel not in PAPEIS:
        raise Invalido("Papel inválido: use fundador, admin, operador ou leitor.")
    return papel


def sem_segredo(linha: dict) -> dict:
    return {chave: valor for chave, valor in linha.items() if chave != "senha_hash"}


def publica(linha: dict) -> dict:
    pessoa = sem_segredo(linha)
    pessoa.pop("sessao_id", None)
    pessoa.pop("sessao_criada_em", None)
    pessoa["ativo"] = bool(pessoa.get("ativo"))
    pessoa["deve_trocar_senha"] = bool(pessoa.get("deve_trocar_senha"))
    return pessoa


def contar(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM people").fetchone()[0])


def contar_admins(conn: sqlite3.Connection, ativos: bool = True) -> int:
    if ativos:
        linha = conn.execute("SELECT COUNT(*) FROM people WHERE papel IN ('fundador', 'admin') AND ativo = 1").fetchone()
    else:
        linha = conn.execute("SELECT COUNT(*) FROM people WHERE papel IN ('fundador', 'admin')").fetchone()
    return int(linha[0])


def criar(
    conn: sqlite3.Connection,
    nome: str,
    email: str,
    papel: str = "operador",
    senha: str | None = None,
    deve_trocar_senha: bool = False,
    *, confirmar: bool = True,
) -> dict:
    nome_limpo = _validar_nome(nome)
    email_limpo = normalizar_email(email)
    papel_limpo = _validar_papel(papel)
    if conn.execute("SELECT 1 FROM people WHERE email = ?", (email_limpo,)).fetchone():
        raise Conflito("Já existe uma pessoa com esse e-mail.")
    guardado = pessoas_senha.gerar_hash(senha) if senha else pessoas_senha.gerar_hash_aleatorio()
    instante = _agora()
    pessoa_id = str(uuid.uuid4())
    conn.execute(
        """
        INSERT INTO people
            (id, nome, email, papel, ativo, senha_hash, deve_trocar_senha, criado_em, atualizado_em, ultimo_login_em)
        VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, NULL)
        """,
        (
            pessoa_id,
            nome_limpo,
            email_limpo,
            papel_limpo,
            guardado,
            1 if deve_trocar_senha else 0,
            instante,
            instante,
        ),
    )
    if confirmar:
        conn.commit()
    return obter(conn, pessoa_id)


def obter(conn: sqlite3.Connection, pessoa_id: str, com_segredo: bool = False) -> dict:
    linha = conn.execute("SELECT * FROM people WHERE id = ?", (pessoa_id,)).fetchone()
    if linha is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    pessoa = dict(linha)
    return pessoa if com_segredo else publica(pessoa)


def por_email(conn: sqlite3.Connection, email: str | None) -> dict | None:
    try:
        normalizado = normalizar_email(email)
    except Invalido:
        return None
    linha = conn.execute("SELECT * FROM people WHERE email = ?", (normalizado,)).fetchone()
    return dict(linha) if linha else None


def listar(
    conn: sqlite3.Connection,
    equipe_id: str | None = None,
    papel: str | None = None,
    ativo: bool | None = None,
    busca: str | None = None,
) -> list[dict]:
    condicoes = []
    valores: list[object] = []
    if equipe_id:
        condicoes.append("EXISTS (SELECT 1 FROM team_members m WHERE m.pessoa_id = p.id AND m.equipe_id = ?)")
        valores.append(equipe_id)
    if papel:
        condicoes.append("p.papel = ?")
        valores.append(papel)
    if ativo is not None:
        condicoes.append("p.ativo = ?")
        valores.append(1 if ativo else 0)
    if busca:
        condicoes.append("(p.nome LIKE ? OR p.email LIKE ?)")
        termo = f"%{busca.strip()}%"
        valores.extend([termo, termo])
    onde = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
    linhas = conn.execute(
        f"SELECT p.* FROM people p{onde} ORDER BY p.ativo DESC, p.nome COLLATE NOCASE",
        valores,
    ).fetchall()
    return [publica(dict(linha)) for linha in linhas]


def atualizar(
    conn: sqlite3.Connection,
    pessoa_id: str,
    nome: str | None = None,
    papel: str | None = None,
    ativo: bool | None = None,
) -> dict:
    atual = obter(conn, pessoa_id, com_segredo=True)
    novo_nome = _validar_nome(nome) if nome is not None else atual["nome"]
    novo_papel = _validar_papel(papel) if papel is not None else atual["papel"]
    novo_ativo = int(ativo) if ativo is not None else int(atual["ativo"])
    perde_admin = bool(atual["ativo"]) and atual["papel"] == "admin" and (
        novo_papel != "admin" or not novo_ativo
    )
    if perde_admin and contar_admins(conn) <= 1:
        raise Conflito("Precisa ficar pelo menos um administrador ativo.")
    conn.execute(
        "UPDATE people SET nome = ?, papel = ?, ativo = ?, atualizado_em = ? WHERE id = ?",
        (novo_nome, novo_papel, novo_ativo, _agora(), pessoa_id),
    )
    conn.commit()
    if not novo_ativo:
        sessoes.revogar_da_pessoa(conn, pessoa_id)
    return obter(conn, pessoa_id)


def desativar(conn: sqlite3.Connection, pessoa_id: str) -> dict:
    return atualizar(conn, pessoa_id, ativo=False)


def definir_senha(
    conn: sqlite3.Connection, pessoa_id: str, senha: str, temporaria: bool = True
) -> dict:
    obter(conn, pessoa_id)
    guardado = pessoas_senha.gerar_hash(senha)
    conn.execute(
        "UPDATE people SET senha_hash = ?, deve_trocar_senha = ?, atualizado_em = ? WHERE id = ?",
        (guardado, 1 if temporaria else 0, _agora(), pessoa_id),
    )
    conn.commit()
    sessoes.revogar_da_pessoa(conn, pessoa_id)
    return obter(conn, pessoa_id)


def trocar_senha(
    conn: sqlite3.Connection, pessoa_id: str, senha_atual: str, senha_nova: str, sessao_id: str | None
) -> None:
    atual = obter(conn, pessoa_id, com_segredo=True)
    if not pessoas_senha.conferir(senha_atual, atual["senha_hash"]):
        raise Invalido("A senha atual não confere.")
    pessoas_senha.conferir_forca(senha_nova)
    redefinir_senha_da_sessao(conn, pessoa_id, senha_nova, sessao_id)


def redefinir_senha_da_sessao(conn, pessoa_id, senha_nova, sessao_id):
    if not senha_nova or not sessao_id:
        raise Invalido("Informe a nova senha em uma sessão válida.")
    guardado = pessoas_senha.hash_de_senha_validada(senha_nova)
    conn.execute(
        "UPDATE people SET senha_hash = ?, deve_trocar_senha = 0, atualizado_em = ? WHERE id = ?",
        (guardado, _agora(), pessoa_id),
    )
    conn.commit()
    sessoes.revogar_outras(conn, pessoa_id, sessao_id)


def registrar_login(conn: sqlite3.Connection, pessoa_id: str) -> None:
    conn.execute("UPDATE people SET ultimo_login_em = ? WHERE id = ?", (_agora(), pessoa_id))
    conn.commit()


def importar(conn: sqlite3.Connection, itens: list[dict], simular: bool) -> dict:
    novas: list[dict] = []
    repetidas: list[dict] = []
    invalidas: list[dict] = []
    vistos: set[str] = set()
    for item in itens:
        if not isinstance(item, dict):
            invalidas.append({"nome": "", "email": "", "motivo": "item inválido"})
            continue
        nome = str(item.get("nome") or item.get("name") or "").strip()
        email = str(item.get("email") or "").strip()
        try:
            email_limpo = normalizar_email(email)
            nome_limpo = _validar_nome(nome)
        except Invalido as erro:
            invalidas.append({"nome": nome, "email": email, "motivo": str(erro)})
            continue
        if email_limpo in vistos or conn.execute(
            "SELECT 1 FROM people WHERE email = ?", (email_limpo,)
        ).fetchone():
            repetidas.append({"nome": nome_limpo, "email": email_limpo})
            continue
        vistos.add(email_limpo)
        novas.append({"nome": nome_limpo, "email": email_limpo})
        if not simular:
            criar(conn, nome_limpo, email_limpo, "operador", None, True)
    return {
        "simulado": simular,
        "novas": novas,
        "repetidas": repetidas,
        "invalidas": invalidas,
    }
