from __future__ import annotations

import datetime
import os
import sqlite3

from . import database, metas, tarefas
from .settings_store import load_settings

NOME_ATRASADA = "tarefa_atrasada"
NOME_META = "meta_fora_do_ritmo"
NOME_PARADO = "perfil_parado"

_SISTEMA = {"id": "automacao", "nome": "Automação", "papel": "admin", "virtual": True}


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _config(config: dict | None = None) -> dict:
    dados = config if config is not None else load_settings()
    return dados.get("crm_automacoes") or {}


def ligado(config: dict | None = None) -> bool:
    return bool(_config(config).get("ligado"))


def _dias_parado(config: dict | None) -> int:
    try:
        return max(1, int(_config(config).get("dias_parado") or 7))
    except (TypeError, ValueError):
        return 7


def _ja_rodou(conn: sqlite3.Connection, nome: str, alvo_id: str, dia: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM automation_runs WHERE nome = ? AND alvo_id = ? AND dia = ?",
        (nome, alvo_id, dia),
    ).fetchone() is not None


def _marcar(conn: sqlite3.Connection, nome: str, alvo_id: str, dia: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO automation_runs (nome, alvo_id, dia) VALUES (?, ?, ?)",
        (nome, alvo_id, dia),
    )
    conn.commit()


def _ultimo_uso_do_perfil(perfil_id: str) -> datetime.datetime | None:
    caminho = database.DATA_DIR / "profiles" / perfil_id
    try:
        instante = os.path.getmtime(caminho)
    except OSError:
        return None
    return datetime.datetime.fromtimestamp(instante, datetime.timezone.utc)


def executar(
    conn: sqlite3.Connection, hoje: str | None = None, ligado_agora: bool | None = None
) -> dict:
    if ligado_agora is None and not ligado():
        return {"rodou": False, "atrasadas": 0, "metas": 0, "perfis": 0}
    dia = hoje or datetime.date.today().isoformat()
    return {
        "rodou": True,
        "atrasadas": _marcar_atrasadas(conn, dia),
        "metas": _cobrar_metas(conn, dia),
        "perfis": _cobrar_perfis(conn, dia),
    }


def _marcar_atrasadas(conn: sqlite3.Connection, dia: str) -> int:
    linhas = conn.execute(
        """
        SELECT * FROM tasks
        WHERE prazo IS NOT NULL AND prazo < ? AND estado NOT IN ('feito', 'cancelada')
        """,
        (dia,),
    ).fetchall()
    total = 0
    for linha in linhas:
        tarefa = dict(linha)
        if _ja_rodou(conn, NOME_ATRASADA, tarefa["id"], dia):
            continue
        texto = f"A tarefa venceu em {tarefa['prazo']} e continua em {tarefa['estado']}."
        tarefas.registrar(
            conn, tarefa["id"], _SISTEMA, "automatico", texto, alvo_id=tarefa.get("responsavel_id")
        )
        _marcar(conn, NOME_ATRASADA, tarefa["id"], dia)
        total += 1
    return total


def _cobrar_metas(conn: sqlite3.Connection, dia: str) -> int:
    linhas = conn.execute(
        "SELECT * FROM goals WHERE fim IS NOT NULL AND responsavel_id IS NOT NULL"
    ).fetchall()
    total = 0
    for linha in linhas:
        meta = dict(linha)
        if _ja_rodou(conn, NOME_META, meta["id"], dia):
            continue
        if not _fora_do_ritmo(meta, dia):
            continue
        tarefas.criar(
            conn,
            _SISTEMA,
            {
                "titulo": f"Meta atrasada: {meta['titulo']}",
                "descricao": _descricao_da_meta(meta),
                "estado": "a_fazer",
                "prioridade": "alta",
                "responsavel_id": meta["responsavel_id"],
                "equipe_id": meta.get("equipe_id"),
                "prazo": meta["fim"],
            },
        )
        _marcar(conn, NOME_META, meta["id"], dia)
        total += 1
    return total


def _descricao_da_meta(meta: dict) -> str:
    atual = metas.percentual(meta["alvo"], meta["valor_atual"])
    if atual is None:
        return "A meta está sem alvo definido. Defina o alvo para acompanhar."
    return f"A meta está em {atual:.1f}% e o prazo termina em {meta['fim']}."


def _fora_do_ritmo(meta: dict, dia: str) -> bool:
    try:
        inicio = datetime.date.fromisoformat(str(meta["inicio"])[:10])
        fim = datetime.date.fromisoformat(str(meta["fim"])[:10])
        agora = datetime.date.fromisoformat(dia)
    except (TypeError, ValueError):
        return False
    if fim < agora or inicio >= fim:
        return False
    decorrido = (agora - inicio).days / max(1, (fim - inicio).days)
    atual = metas.percentual(meta["alvo"], meta["valor_atual"])
    if atual is None:
        return False
    return atual < 100.0 * max(0.0, decorrido) - 10.0


def _cobrar_perfis(conn: sqlite3.Connection, dia: str) -> int:
    linhas = conn.execute(
        """
        SELECT p.id, p.name, p.owner_person_id, pp.pessoa_id AS titular FROM profiles p
        LEFT JOIN personal_profiles pp ON pp.profile_id = p.id
        WHERE p.owner_person_id IS NOT NULL AND p.archived_at IS NULL
        """
    ).fetchall()
    limite = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=_dias_parado(None))
    total = 0
    for linha in linhas:
        perfil = dict(linha)
        if _ja_rodou(conn, NOME_PARADO, perfil["id"], dia):
            continue
        if perfil["titular"] and perfil["titular"] != perfil["owner_person_id"]:
            continue
        ultimo = _ultimo_uso_do_perfil(perfil["id"])
        if ultimo is None or ultimo > limite:
            continue
        tarefas.criar(
            conn,
            _SISTEMA,
            {
                "titulo": f"Perfil parado há dias: {perfil['name']}",
                "descricao": f"O perfil {perfil['name']} não é usado desde {ultimo.date().isoformat()}.",
                "prioridade": "media",
                "responsavel_id": perfil["owner_person_id"],
                "links": [] if perfil["titular"] else [{"kind": "perfil", "ref_id": perfil["id"]}],
            },
        )
        _marcar(conn, NOME_PARADO, perfil["id"], dia)
        total += 1
    return total
