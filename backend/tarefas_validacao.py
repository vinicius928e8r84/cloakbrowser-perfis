import datetime
import re
import sqlite3

from .crm_erros import Invalido, NaoEncontrado

ESTADOS = ("a_fazer", "fazendo", "revisao", "feito", "cancelada")
PRIORIDADES = ("baixa", "media", "alta", "urgente")
_TAMANHO_DO_TITULO = 200
_TAMANHO_DO_TEXTO = 5000

_CREDENCIAL = (
    re.compile(r"\b[A-Za-z0-9._%+-]+:[^@\s/]{2,}@[A-Za-z0-9.-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}", re.IGNORECASE),
    re.compile(r"\b(?:senha|password|passwd|pwd)\s*[:=]\s*\S{4,}", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9_-]{43}\b"),
)


def parece_credencial(texto: str | None) -> bool:
    if not texto:
        return False
    return any(padrao.search(texto) for padrao in _CREDENCIAL)


def _texto(
    valor: str | None, campo: str, limite: int = _TAMANHO_DO_TEXTO, obrigatorio: bool = False
) -> str | None:
    limpo = (valor or "").strip()
    if not limpo:
        if obrigatorio:
            raise Invalido(f"O campo {campo} é obrigatório.")
        return None
    if len(limpo) > limite:
        raise Invalido(f"O campo {campo} passa de {limite} caracteres.")
    if parece_credencial(limpo):
        raise Invalido(
            "Isso parece uma credencial. Guarde a credencial no perfil, não na tarefa."
        )
    return limpo


def _validar_estado(estado: str | None) -> str:
    valor = estado or "a_fazer"
    if valor not in ESTADOS:
        raise Invalido(f"Estado inválido: use {', '.join(ESTADOS)}.")
    return valor


def _validar_prioridade(prioridade: str | None) -> str:
    valor = prioridade or "media"
    if valor not in PRIORIDADES:
        raise Invalido(f"Prioridade inválida: use {', '.join(PRIORIDADES)}.")
    return valor


def _validar_prazo(prazo: str | None) -> str | None:
    if not prazo:
        return None
    texto = str(prazo).strip()
    for formato in ("%Y-%m-%d",):
        try:
            return datetime.datetime.strptime(texto, formato).date().isoformat()
        except ValueError:
            continue
    try:
        lido = datetime.datetime.fromisoformat(texto)
    except ValueError as erro:
        raise Invalido("Data inválida: use AAAA-MM-DD.") from erro
    return lido.date().isoformat()


def _pessoa_existe(conn: sqlite3.Connection, pessoa_id: str | None) -> str | None:
    if not pessoa_id:
        return None
    linha = conn.execute("SELECT id, ativo FROM people WHERE id = ?", (pessoa_id,)).fetchone()
    if linha is None:
        raise NaoEncontrado("Pessoa não encontrada.")
    if not linha["ativo"]:
        raise Invalido("Essa pessoa está desativada.")
    return linha["id"]


def _equipe_existe(conn: sqlite3.Connection, equipe_id: str | None) -> str | None:
    if not equipe_id:
        return None
    if conn.execute("SELECT 1 FROM teams WHERE id = ?", (equipe_id,)).fetchone() is None:
        raise NaoEncontrado("Equipe não encontrada.")
    return equipe_id


def _rotulo_do_alvo(conn: sqlite3.Connection, kind: str, ref_id: str) -> str | None:
    if kind == "perfil":
        linha = conn.execute("SELECT name FROM profiles WHERE id = ?", (ref_id,)).fetchone()
        return linha["name"] if linha else None
    return None


def _mostrar_equipe(valor) -> bool:
    if not isinstance(valor, bool):
        raise Invalido("Informe se a tarefa deve ser mostrada à equipe.")
    return valor
