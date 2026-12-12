from __future__ import annotations

import datetime
import math
import sqlite3
import uuid

from . import acesso_perfis, equipes, tarefas
from .crm_erros import Invalido, NaoEncontrado, Proibido

METRICAS = ("manual", "perfis_ativos", "lotes_concluidos", "tarefas_concluidas")
PERIODOS = ("semana", "mes", "trimestre", "livre")
_TAMANHO_DO_TITULO = 200
_TAMANHO_DA_OBSERVACAO = 2000

_SELECT = """
    SELECT g.*, r.nome AS responsavel_nome, e.nome AS equipe_nome
    FROM goals g
    LEFT JOIN people r ON r.id = g.responsavel_id
    LEFT JOIN teams e ON e.id = g.equipe_id
"""


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def percentual(alvo: float | None, valor: float | None) -> float | None:
    if not alvo:
        return None
    return round(100.0 * float(valor or 0) / float(alvo), 1)


def _validar_metrica(metrica: str | None) -> str:
    valor = metrica or "manual"
    if valor not in METRICAS:
        raise Invalido(f"Métrica inválida: use {', '.join(METRICAS)}.")
    return valor


def _validar_periodo(periodo: str | None) -> str:
    valor = periodo or "mes"
    if valor not in PERIODOS:
        raise Invalido(f"Período inválido: use {', '.join(PERIODOS)}.")
    return valor


def _data(valor: str | None, campo: str) -> str | None:
    if not valor:
        return None
    try:
        return datetime.date.fromisoformat(str(valor).strip()[:10]).isoformat()
    except ValueError as erro:
        raise Invalido(f"Data inválida em {campo}: use AAAA-MM-DD.") from erro


def _numero(valor: object, campo: str) -> float:
    mensagem = f"O campo {campo} precisa ser um número finito."
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise Invalido(mensagem)
    try:
        numero = float(valor)
    except (OverflowError, ValueError) as erro:
        raise Invalido(mensagem) from erro
    if not math.isfinite(numero):
        raise Invalido(mensagem)
    return numero


def _pessoa_existe(conn: sqlite3.Connection, pessoa_id: str | None) -> str | None:
    if not pessoa_id:
        return None
    if conn.execute("SELECT 1 FROM people WHERE id = ?", (pessoa_id,)).fetchone() is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    return pessoa_id


def _equipe_existe(conn: sqlite3.Connection, equipe_id: str | None) -> str | None:
    if not equipe_id:
        return None
    if conn.execute("SELECT 1 FROM teams WHERE id = ?", (equipe_id,)).fetchone() is None:
        raise NaoEncontrado("Equipe não encontrada.")
    return equipe_id


def _publica(linha: dict) -> dict:
    meta = dict(linha)
    meta["percentual"] = percentual(meta.get("alvo"), meta.get("valor_atual"))
    meta["responsavel"] = (
        {"id": meta["responsavel_id"], "nome": meta.pop("responsavel_nome")}
        if meta.get("responsavel_id")
        else None
    )
    if not meta.get("responsavel_id"):
        meta.pop("responsavel_nome", None)
    meta["equipe"] = (
        {"id": meta["equipe_id"], "nome": meta.pop("equipe_nome")}
        if meta.get("equipe_id")
        else None
    )
    if not meta.get("equipe_id"):
        meta.pop("equipe_nome", None)
    return meta


def _visivel(conn: sqlite3.Connection, pessoa: dict, meta: dict) -> bool:
    if acesso_perfis.e_admin(pessoa) or acesso_perfis.eh_virtual(pessoa):
        return True
    if meta.get("responsavel_id") == pessoa.get("id"):
        return True
    if meta.get("equipe_id") and meta["equipe_id"] in equipes.ids_das_equipes(conn, pessoa["id"]):
        return True
    return False


def criar(conn: sqlite3.Connection, pessoa: dict, dados: dict) -> dict:
    acesso_perfis.exigir_escrita(pessoa)
    titulo = (dados.get("titulo") or "").strip()
    if not titulo or len(titulo) > _TAMANHO_DO_TITULO:
        raise Invalido(f"O título da meta precisa de 1 a {_TAMANHO_DO_TITULO} caracteres.")
    metrica = _validar_metrica(dados.get("metrica"))
    periodo = _validar_periodo(dados.get("periodo"))
    alvo = _numero(dados.get("alvo"), "alvo")
    if alvo < 0:
        raise Invalido("O alvo não pode ser negativo.")
    valor_atual = _numero(dados.get("valor_atual", 0), "valor atual")
    inicio = _data(dados.get("inicio"), "início")
    fim = _data(dados.get("fim"), "fim")
    if inicio and fim and fim < inicio:
        raise Invalido("O fim da meta é antes do início.")
    responsavel_id = _pessoa_existe(conn, dados.get("responsavel_id"))
    equipe_id = _equipe_existe(conn, dados.get("equipe_id"))
    if not acesso_perfis.e_admin(pessoa) and acesso_perfis.papel_de(pessoa) == "operador":
        permitidas = equipes.ids_das_equipes(conn, pessoa["id"])
        if equipe_id and equipe_id not in permitidas:
            raise Proibido("Você só cria meta para a sua equipe.")
        if not equipe_id:
            responsavel_id = responsavel_id or pessoa["id"]
    if responsavel_id is None and equipe_id is None and not pessoa.get("virtual"):
        responsavel_id = pessoa["id"]
    meta_id = str(uuid.uuid4())
    instante = _agora()
    conn.execute(
        """
        INSERT INTO goals
            (id, titulo, metrica, alvo, valor_atual, periodo, inicio, fim, responsavel_id,
             equipe_id, criado_em, atualizado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            meta_id,
            titulo,
            metrica,
            alvo,
            valor_atual,
            periodo,
            inicio,
            fim,
            responsavel_id,
            equipe_id,
            instante,
            instante,
        ),
    )
    conn.commit()
    return obter(conn, pessoa, meta_id)


def obter(conn: sqlite3.Connection, pessoa: dict, meta_id: str) -> dict:
    linha = conn.execute(f"{_SELECT} WHERE g.id = ?", (meta_id,)).fetchone()
    if linha is None:
        raise NaoEncontrado("Meta não encontrada.")
    meta = dict(linha)
    if not _visivel(conn, pessoa, meta):
        raise NaoEncontrado("Meta não encontrada.")
    return _publica(meta)


def listar(
    conn: sqlite3.Connection,
    pessoa: dict,
    periodo: str | None = None,
    equipe_id: str | None = None,
    responsavel_id: str | None = None,
) -> list[dict]:
    condicoes = []
    valores: list[object] = []
    if periodo:
        condicoes.append("g.periodo = ?")
        valores.append(periodo)
    if equipe_id:
        condicoes.append("g.equipe_id = ?")
        valores.append(equipe_id)
    if responsavel_id:
        condicoes.append("g.responsavel_id = ?")
        valores.append(responsavel_id)
    onde = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
    linhas = conn.execute(f"{_SELECT}{onde} ORDER BY g.criado_em DESC", valores).fetchall()
    return [_publica(dict(linha)) for linha in linhas if _visivel(conn, pessoa, dict(linha))]


def atualizar(conn: sqlite3.Connection, pessoa: dict, meta_id: str, dados: dict) -> dict:
    meta = obter(conn, pessoa, meta_id)
    acesso_perfis.exigir_escrita(pessoa)
    campos: dict[str, object] = {}
    if "titulo" in dados:
        titulo = (dados.get("titulo") or "").strip()
        if not titulo or len(titulo) > _TAMANHO_DO_TITULO:
            raise Invalido("Título inválido.")
        campos["titulo"] = titulo
    if "alvo" in dados:
        campos["alvo"] = _numero(dados.get("alvo"), "alvo")
    if "periodo" in dados:
        campos["periodo"] = _validar_periodo(dados.get("periodo"))
    if "metrica" in dados:
        campos["metrica"] = _validar_metrica(dados.get("metrica"))
    if "inicio" in dados:
        campos["inicio"] = _data(dados.get("inicio"), "início")
    if "fim" in dados:
        campos["fim"] = _data(dados.get("fim"), "fim")
    if "responsavel_id" in dados:
        campos["responsavel_id"] = _pessoa_existe(conn, dados.get("responsavel_id"))
    if "equipe_id" in dados:
        campos["equipe_id"] = _equipe_existe(conn, dados.get("equipe_id"))
    if not campos:
        return meta
    atribuicoes = ", ".join(f"{coluna} = ?" for coluna in campos)
    conn.execute(
        f"UPDATE goals SET {atribuicoes}, atualizado_em = ? WHERE id = ?",
        [*campos.values(), _agora(), meta_id],
    )
    conn.commit()
    return obter(conn, pessoa, meta_id)


def lancar_progresso(
    conn: sqlite3.Connection,
    pessoa: dict,
    meta_id: str,
    valor: object,
    observacao: str | None = None,
) -> dict:
    obter(conn, pessoa, meta_id)
    acesso_perfis.exigir_escrita(pessoa)
    numero = _numero(valor, "valor")
    texto = (observacao or "").strip() or None
    if texto and tarefas.parece_credencial(texto):
        raise Invalido("Isso parece uma credencial. Não registre credencial na meta.")
    if texto and len(texto) > _TAMANHO_DA_OBSERVACAO:
        raise Invalido("Observação longa demais.")
    instante = _agora()
    snapshot_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO goal_snapshots (id, goal_id, valor, observacao, pessoa_id, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
        (snapshot_id, meta_id, numero, texto, _id_de(pessoa), instante),
    )
    conn.execute(
        "UPDATE goals SET valor_atual = ?, atualizado_em = ? WHERE id = ?",
        (numero, instante, meta_id),
    )
    conn.commit()
    return {
        "id": snapshot_id,
        "goal_id": meta_id,
        "valor": numero,
        "observacao": texto,
        "pessoa_id": _id_de(pessoa),
        "criado_em": instante,
    }


def _id_de(pessoa: dict) -> str | None:
    if pessoa.get("virtual") or pessoa.get("id") in acesso_perfis.VIRTUAIS:
        return None
    return pessoa.get("id")


def historico(
    conn: sqlite3.Connection,
    pessoa: dict,
    meta_id: str,
    desde: str | None = None,
    limite: int = 50,
) -> list[dict]:
    obter(conn, pessoa, meta_id)
    condicoes = ["goal_id = ?"]
    valores: list[object] = [meta_id]
    if desde:
        condicoes.append("criado_em > ?")
        valores.append(desde)
    limite = max(1, min(int(limite or 50), 200))
    linhas = conn.execute(
        f"SELECT * FROM goal_snapshots WHERE {' AND '.join(condicoes)} ORDER BY criado_em DESC LIMIT ?",
        [*valores, limite],
    ).fetchall()
    return [dict(linha) for linha in reversed(linhas)]
