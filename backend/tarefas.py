from __future__ import annotations

import datetime
import json
import re
import sqlite3
import uuid

from . import acesso_perfis
from .tarefas_resumo import pode_editar, pode_gerenciar, resumo, links_da
from .crm_erros import Conflito, Invalido, NaoEncontrado, Proibido

ESTADOS = ("a_fazer", "fazendo", "revisao", "feito", "cancelada")
ESTADOS_FECHADOS = ("feito", "cancelada")
PRIORIDADES = ("baixa", "media", "alta", "urgente")
KINDS_DE_LINK = ("perfil", "documento", "loja")
KINDS_ATIVOS = ("perfil",)
_TAMANHO_DO_TITULO = 200
_TAMANHO_DO_TEXTO = 5000

_CREDENCIAL = (
    re.compile(r"\b[A-Za-z0-9._%+-]+:[^@\s/]{2,}@[A-Za-z0-9.-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}", re.IGNORECASE),
    re.compile(r"\b(?:senha|password|passwd|pwd)\s*[:=]\s*\S{4,}", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9_-]{43}\b"),
)

_SELECT = """
    SELECT t.*, r.nome AS responsavel_nome, e.nome AS equipe_nome
    FROM tasks t
    LEFT JOIN people r ON r.id = t.responsavel_id
    LEFT JOIN teams e ON e.id = t.equipe_id
"""


def _agora() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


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


def _proxima_ordem(conn: sqlite3.Connection) -> int:
    linha = conn.execute("SELECT COALESCE(MAX(sort_order), 0) FROM tasks").fetchone()
    return int(linha[0]) + 100


def registrar(
    conn: sqlite3.Connection,
    tarefa_id: str,
    pessoa: dict | None,
    tipo: str,
    texto: str | None = None,
    alvo_id: str | None = None,
    dado: dict | None = None,
) -> dict:
    evento_id = str(uuid.uuid4())
    instante = _agora()
    conn.execute(
        """
        INSERT INTO task_events (id, task_id, pessoa_id, alvo_id, tipo, texto, dado, criado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (evento_id, tarefa_id, _id_de(pessoa), alvo_id, tipo, texto, _json(dado), instante),
    )
    conn.commit()
    return {
        "id": evento_id,
        "task_id": tarefa_id,
        "pessoa_id": _id_de(pessoa),
        "alvo_id": alvo_id,
        "tipo": tipo,
        "texto": texto,
        "dado": dado,
        "criado_em": instante,
    }


def _id_de(pessoa: dict | None) -> str | None:
    if not pessoa:
        return None
    if pessoa.get("virtual") or pessoa.get("id") in acesso_perfis.VIRTUAIS:
        return None
    return pessoa.get("id")


def _json(dado: dict | None) -> str | None:
    if dado is None:
        return None
    return json.dumps(dado, ensure_ascii=False)


def _de_json(dado: str | None) -> dict | None:
    if not dado:
        return None
    try:
        return json.loads(dado)
    except (TypeError, ValueError):
        return None


def carregar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str) -> dict:
    linha = conn.execute(f"{_SELECT} WHERE t.id = ?", (tarefa_id,)).fetchone()
    if linha is None:
        raise NaoEncontrado("Tarefa não encontrada.")
    tarefa = dict(linha)
    if not acesso_perfis.tarefa_visivel(conn, pessoa, tarefa):
        raise NaoEncontrado("Tarefa não encontrada.")
    tarefa["mostrar_equipe"] = bool(tarefa["mostrar_equipe"])
    tarefa["pode_editar"] = pode_editar(conn, pessoa, tarefa)
    tarefa["pode_gerenciar"] = pode_gerenciar(conn, pessoa, tarefa)
    return tarefa


def _carregar_para_escrita(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str) -> dict:
    tarefa = carregar(conn, pessoa, tarefa_id)
    if not tarefa["pode_editar"]:
        raise Proibido("Seu acesso é só de leitura.")
    return tarefa


def _exigir_gestao(tarefa):
    if not tarefa["pode_gerenciar"]:
        raise Proibido("Você pode atualizar o andamento das tarefas atribuídas a você.")


def _conferir_responsavel(conn, equipe_id, sub, responsavel_id):
    if not responsavel_id:
        return
    if not conn.execute("""
        SELECT 1 FROM team_members m WHERE m.equipe_id=? AND m.pessoa_id=?
        AND (m.raiz=1 OR EXISTS (SELECT 1 FROM team_member_subdivisions s
        WHERE s.equipe_id=m.equipe_id AND s.pessoa_id=m.pessoa_id AND s.subdivisao=?))
    """, (equipe_id, responsavel_id, sub)).fetchone():
        raise Proibido("Escolha uma pessoa com acesso à pasta da tarefa.")


def _destino_do_grupo(conn, destino, links, pessoa):
    if destino is None:
        return None
    if not isinstance(destino, dict) or not isinstance(destino.get("grupo"), str):
        raise Invalido("Selecione um grupo válido.")
    grupo, sub = destino["grupo"], destino.get("subgrupo")
    if not acesso_perfis.e_admin(pessoa) and not acesso_perfis.permite_pasta(
            acesso_perfis.pastas_da_pessoa(conn, pessoa["id"]), grupo, sub):
        raise Proibido("Você não tem acesso a esta pasta.")
    linha = conn.execute("""
        SELECT l.subdivisoes FROM teams t LEFT JOIN team_layout l ON l.equipe_id=t.id
        WHERE t.nome=?
    """, (grupo,)).fetchone()
    if not linha or (sub is not None and
            sub not in json.loads((linha["subdivisoes"] if linha else None) or "[]")):
        raise Invalido("O grupo ou subgrupo mudou. Atualize a seleção.")
    for link in links:
        if isinstance(link, dict) and link.get("kind") == "perfil":
            pid = link.get("ref_id")
            acesso_perfis.exigir_perfil(conn, pessoa, pid)
            membro = conn.execute("""
                SELECT t.nome, g.subdivisao FROM profiles p
                LEFT JOIN profile_groups g ON g.profile_id=p.id
                LEFT JOIN teams t ON t.id=g.equipe_id WHERE p.id=?
            """, (pid,)).fetchone()
            if not membro or membro["nome"] != grupo or (sub and membro["subdivisao"] != sub):
                raise Invalido("O perfil não pertence ao grupo selecionado.")
    return json.dumps([grupo, sub], ensure_ascii=False, separators=(",", ":")), " / ".join(filter(None, (grupo, sub)))


def _mostrar_equipe(valor) -> bool:
    if not isinstance(valor, bool):
        raise Invalido("Informe se a tarefa deve ser mostrada à equipe.")
    return valor


def _equipe_para_compartilhar(conn, responsavel_id, criador_id):
    for pessoa_id in (responsavel_id, criador_id):
        equipes = conn.execute("SELECT equipe_id FROM team_members WHERE pessoa_id=?", (pessoa_id,)).fetchall()
        if len(equipes) == 1:
            return equipes[0][0]
        if equipes:
            break
    if criador_id in acesso_perfis.VIRTUAIS:
        ativas = conn.execute("SELECT DISTINCT equipe_id FROM team_members LIMIT 2").fetchall()
        if len(ativas) == 1:
            return ativas[0][0]
    if conn.execute("SELECT 1 FROM team_members LIMIT 1").fetchone():
        raise Invalido("Selecione o grupo da equipe para compartilhar a tarefa.")
    return None


def criar(conn: sqlite3.Connection, pessoa: dict, dados: dict) -> dict:
    if not acesso_perfis.e_admin(pessoa) and acesso_perfis.papel_de(pessoa) != "plus":
        raise Proibido("A sua conta pode atualizar as tarefas que recebe.")
    titulo = _texto(dados.get("titulo"), "título", _TAMANHO_DO_TITULO, obrigatorio=True)
    descricao = _texto(dados.get("descricao"), "descrição")
    estado = _validar_estado(dados.get("estado"))
    prioridade = _validar_prioridade(dados.get("prioridade"))
    responsavel_id = _pessoa_existe(conn, dados.get("responsavel_id"))
    equipe_id = _equipe_existe(conn, dados.get("equipe_id"))
    prazo = _validar_prazo(dados.get("prazo"))
    destino = _destino_do_grupo(conn, dados.get("destino"), dados.get("links") or [], pessoa)
    if acesso_perfis.papel_de(pessoa) == "plus":
        grupos = acesso_perfis.grupos_gerenciados(conn, pessoa)
        grupo, sub = json.loads(destino[0]) if destino else (grupos.get(equipe_id), None)
        equipe_id = next((identificador for identificador, nome in grupos.items() if nome == grupo), None)
        if not equipe_id:
            raise Proibido("Crie tarefas apenas nos grupos que você gerencia.")
        if not destino:
            destino = _destino_do_grupo(conn, {"grupo": grupo}, dados.get("links") or [], pessoa)
        _conferir_responsavel(conn, equipe_id, sub, responsavel_id)
    mostrar_equipe = _mostrar_equipe(dados.get("mostrar_equipe", False))
    if mostrar_equipe and not destino and not equipe_id:
        equipe_id = _equipe_para_compartilhar(conn, responsavel_id, pessoa["id"])
    tarefa_id = str(uuid.uuid4())
    instante = _agora()
    conn.execute(
        """
        INSERT INTO tasks
            (id, titulo, descricao, estado, prioridade, responsavel_id, equipe_id, criado_por, mostrar_equipe,
             prazo, concluido_em, sort_order, criado_em, atualizado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tarefa_id,
            titulo,
            descricao,
            estado,
            prioridade,
            responsavel_id,
            equipe_id,
            pessoa["id"],
            mostrar_equipe,
            prazo,
            instante if estado == "feito" else None,
            _proxima_ordem(conn),
            instante,
            instante,
        ),
    )
    if destino:
        conn.execute(
            "INSERT INTO task_links (id,task_id,kind,ref_id,rotulo,criado_em) VALUES (?,?,'grupo',?,?,?)",
            (str(uuid.uuid4()), tarefa_id, *destino, instante),
        )
    conn.commit()
    registrar(conn, tarefa_id, pessoa, "criada", None)
    if responsavel_id and responsavel_id != _id_de(pessoa):
        registrar(conn, tarefa_id, pessoa, "atribuida", None, alvo_id=responsavel_id)
    for link in dados.get("links") or []:
        if isinstance(link, dict):
            ligar(conn, pessoa, tarefa_id, link.get("kind"), link.get("ref_id"))
    return obter(conn, pessoa, tarefa_id)


def obter(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str) -> dict:
    tarefa = carregar(conn, pessoa, tarefa_id)
    tarefa["links"] = links_da(conn, tarefa_id)
    tarefa["eventos"] = listar_eventos(conn, pessoa, tarefa_id)
    return tarefa


def listar(
    conn: sqlite3.Connection,
    pessoa: dict,
    estado: str | None = None,
    responsavel_id: str | None = None,
    equipe_id: str | None = None,
    perfil_id: str | None = None,
    prioridade: str | None = None,
    prazo_ate: str | None = None,
    busca: str | None = None,
    limite: int = 50,
) -> list[dict]:
    condicoes = []
    valores: list[object] = []
    if estado:
        condicoes.append("t.estado = ?")
        valores.append(estado)
    if responsavel_id:
        condicoes.append("t.responsavel_id = ?")
        valores.append(responsavel_id)
    if equipe_id:
        condicoes.append("t.equipe_id = ?")
        valores.append(equipe_id)
    if prioridade:
        condicoes.append("t.prioridade = ?")
        valores.append(prioridade)
    if prazo_ate:
        condicoes.append("t.prazo IS NOT NULL AND t.prazo <= ?")
        valores.append(_validar_prazo(prazo_ate))
    if busca:
        condicoes.append("(t.titulo LIKE ? OR t.descricao LIKE ?)")
        termo = f"%{busca.strip()}%"
        valores.extend([termo, termo])
    if perfil_id:
        condicoes.append(
            "EXISTS (SELECT 1 FROM task_links l WHERE l.task_id = t.id AND l.kind = 'perfil' AND l.ref_id = ?)"
        )
        valores.append(perfil_id)
    onde = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
    limite = 0 if limite == 0 else max(1, min(int(limite or 50), 200))
    linhas = conn.execute(
        f"{_SELECT}{onde} ORDER BY t.sort_order, t.criado_em", valores,
    )
    ctx = acesso_perfis.contexto(conn, pessoa)
    visiveis = []
    for linha in linhas:
        tarefa = dict(linha)
        if acesso_perfis.tarefa_visivel(conn, pessoa, tarefa, ctx):
            visiveis.append(tarefa)
            if len(visiveis) == limite:
                break
    return resumo(conn, pessoa, visiveis)


def atualizar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str, dados: dict) -> dict:
    tarefa = _carregar_para_escrita(conn, pessoa, tarefa_id)
    if dados.keys() - {"estado"}:
        _exigir_gestao(tarefa)
    if acesso_perfis.papel_de(pessoa) == "plus":
        if "equipe_id" in dados and dados["equipe_id"] != tarefa["equipe_id"]:
            raise Proibido("A equipe da tarefa não pode ser alterada.")
        if "responsavel_id" in dados:
            destino = conn.execute("SELECT ref_id FROM task_links WHERE task_id=? AND kind='grupo'", (tarefa_id,)).fetchone()
            grupo, sub = json.loads(destino[0]) if destino else (None, None)
            equipe_id = tarefa["equipe_id"]
            if grupo:
                equipe_id = next((i for i, nome in acesso_perfis.grupos_gerenciados(conn, pessoa).items() if nome == grupo), None)
            _conferir_responsavel(conn, equipe_id, sub, dados["responsavel_id"])
    campos: dict[str, object] = {}
    if "mostrar_equipe" in dados:
        campos["mostrar_equipe"] = _mostrar_equipe(dados["mostrar_equipe"])
    if "titulo" in dados:
        campos["titulo"] = _texto(dados.get("titulo"), "título", _TAMANHO_DO_TITULO, obrigatorio=True)
    if "descricao" in dados:
        campos["descricao"] = _texto(dados.get("descricao"), "descrição")
    if "prioridade" in dados:
        campos["prioridade"] = _validar_prioridade(dados.get("prioridade"))
    if "prazo" in dados:
        campos["prazo"] = _validar_prazo(dados.get("prazo"))
    if "responsavel_id" in dados:
        campos["responsavel_id"] = _pessoa_existe(conn, dados.get("responsavel_id"))
    if "equipe_id" in dados:
        campos["equipe_id"] = _equipe_existe(conn, dados.get("equipe_id"))
    if campos.get("mostrar_equipe", tarefa["mostrar_equipe"]) and not campos.get("equipe_id", tarefa["equipe_id"]):
        if not conn.execute("SELECT 1 FROM task_links WHERE task_id=? AND kind='grupo'", (tarefa_id,)).fetchone():
            campos["equipe_id"] = _equipe_para_compartilhar(conn, campos.get("responsavel_id", tarefa["responsavel_id"]), tarefa["criado_por"])
    estado_novo = None
    if "estado" in dados:
        estado_novo = _validar_estado(dados.get("estado"))
        if estado_novo == "cancelada":
            _exigir_gestao(tarefa)
        campos["estado"] = estado_novo
        campos["concluido_em"] = _agora() if estado_novo == "feito" else None
    if not campos:
        return obter(conn, pessoa, tarefa_id)
    atribuicoes = ", ".join(f"{coluna} = ?" for coluna in campos)
    conn.execute(
        f"UPDATE tasks SET {atribuicoes}, atualizado_em = ? WHERE id = ?",
        [*campos.values(), _agora(), tarefa_id],
    )
    conn.commit()
    if estado_novo and estado_novo != tarefa["estado"]:
        registrar(
            conn, tarefa_id, pessoa, "mudanca", None,
            dado={"estado": {"de": tarefa["estado"], "para": estado_novo}},
        )
    if "responsavel_id" in campos and campos["responsavel_id"] != tarefa["responsavel_id"]:
        alvo = campos["responsavel_id"]
        if alvo and alvo != _id_de(pessoa):
            registrar(conn, tarefa_id, pessoa, "atribuida", None, alvo_id=str(alvo))
    if "responsavel_id" in campos and pessoa["id"] == tarefa["responsavel_id"] and pessoa["id"] != tarefa["criado_por"]:
        if not acesso_perfis.tarefa_visivel_por_id(conn, pessoa, tarefa_id):
            return {"id": tarefa_id, "acesso_removido": True}
    return obter(conn, pessoa, tarefa_id)


def reordenar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str, sort_order: int) -> dict:
    _exigir_gestao(_carregar_para_escrita(conn, pessoa, tarefa_id))
    conn.execute(
        "UPDATE tasks SET sort_order = ?, atualizado_em = ? WHERE id = ?",
        (int(sort_order), _agora(), tarefa_id),
    )
    conn.commit()
    return obter(conn, pessoa, tarefa_id)


def remover(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str) -> str:
    tarefa = _carregar_para_escrita(conn, pessoa, tarefa_id)
    _exigir_gestao(tarefa)
    if acesso_perfis.e_admin(pessoa):
        conn.execute("DELETE FROM tasks WHERE id = ?", (tarefa_id,))
        conn.commit()
        return "apagada"
    if tarefa["estado"] == "cancelada":
        raise Conflito("Essa tarefa já está cancelada.")
    conn.execute(
        "UPDATE tasks SET estado = 'cancelada', atualizado_em = ? WHERE id = ?",
        (_agora(), tarefa_id),
    )
    conn.commit()
    registrar(conn, tarefa_id, pessoa, "mudanca", None, dado={"estado": {"de": tarefa["estado"], "para": "cancelada"}})
    return "cancelada"


def comentar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str, texto: str | None) -> dict:
    _carregar_para_escrita(conn, pessoa, tarefa_id)
    limpo = _texto(texto, "comentário", obrigatorio=True)
    evento = registrar(conn, tarefa_id, pessoa, "comentario", limpo)
    for alvo in _mencionados(conn, limpo):
        registrar(conn, tarefa_id, pessoa, "mencao", limpo, alvo_id=alvo)
    return evento


def _mencionados(conn: sqlite3.Connection, texto: str) -> list[str]:
    alvos = []
    for bruto in re.findall(r"@([\w.@-]{2,254})", texto):
        token = bruto.rstrip(".").lower()
        linha = conn.execute(
            "SELECT id FROM people WHERE ativo = 1 AND (email = ? OR email LIKE ?) LIMIT 1",
            (token, f"{token}@%"),
        ).fetchone()
        if linha and linha["id"] not in alvos:
            alvos.append(linha["id"])
    return alvos


def listar_eventos(
    conn: sqlite3.Connection,
    pessoa: dict,
    tarefa_id: str,
    desde: str | None = None,
    limite: int = 50,
) -> list[dict]:
    carregar(conn, pessoa, tarefa_id)
    condicoes = ["e.task_id = ?"]
    valores: list[object] = [tarefa_id]
    if desde:
        condicoes.append("e.criado_em > ?")
        valores.append(desde)
    limite = max(1, min(int(limite or 50), 200))
    linhas = conn.execute(
        f"""
        SELECT e.*, p.nome AS pessoa_nome
        FROM task_events e
        LEFT JOIN people p ON p.id = e.pessoa_id
        WHERE {' AND '.join(condicoes)}
        ORDER BY e.criado_em DESC
        LIMIT ?
        """,
        [*valores, limite],
    ).fetchall()
    eventos = []
    for linha in reversed(linhas):
        evento = dict(linha)
        evento["dado"] = _de_json(evento.get("dado"))
        eventos.append(evento)
    return eventos


def ligar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str, kind: str | None, ref_id: str | None) -> dict:
    tarefa = _carregar_para_escrita(conn, pessoa, tarefa_id)
    _exigir_gestao(tarefa)
    if kind not in KINDS_ATIVOS:
        raise Invalido(
            "Nesta versão a tarefa só se liga a perfil. Documentos e lojas entram depois."
        )
    alvo = (ref_id or "").strip()
    if not alvo:
        raise Invalido("Informe o identificador do alvo.")
    rotulo = _rotulo_do_alvo(conn, kind, alvo)
    if rotulo is None:
        raise NaoEncontrado("Perfil não encontrado.")
    acesso_perfis.exigir_perfil(conn, pessoa, alvo)
    if acesso_perfis.papel_de(pessoa) == "plus":
        destino = conn.execute("SELECT equipe_id, subdivisao FROM profile_groups WHERE profile_id=?", (alvo,)).fetchone()
        pasta = conn.execute("SELECT ref_id FROM task_links WHERE task_id=? AND kind='grupo'", (tarefa_id,)).fetchone()
        grupo, sub = json.loads(pasta[0]) if pasta else (None, None)
        grupos = acesso_perfis.grupos_gerenciados(conn, pessoa)
        if grupo is None:
            grupo = grupos.get(tarefa["equipe_id"])
        if not destino or grupos.get(destino["equipe_id"]) != grupo or (sub and sub != destino["subdivisao"]):
            raise Proibido("Vincule apenas perfis da pasta da tarefa.")
    if conn.execute(
        "SELECT 1 FROM task_links WHERE task_id = ? AND kind = ? AND ref_id = ?",
        (tarefa_id, kind, alvo),
    ).fetchone():
        raise Conflito("Essa tarefa já aponta para esse perfil.")
    link_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO task_links (id, task_id, kind, ref_id, rotulo, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
        (link_id, tarefa_id, kind, alvo, rotulo, _agora()),
    )
    conn.commit()
    return {"id": link_id, "kind": kind, "ref_id": alvo, "rotulo": rotulo}


def desligar(conn: sqlite3.Connection, pessoa: dict, tarefa_id: str, link_id: str) -> None:
    _exigir_gestao(_carregar_para_escrita(conn, pessoa, tarefa_id))
    if conn.execute(
        "SELECT 1 FROM task_links WHERE id = ? AND task_id = ?", (link_id, tarefa_id)
    ).fetchone() is None:
        raise NaoEncontrado("Vínculo não encontrado.")
    conn.execute("DELETE FROM task_links WHERE id = ?", (link_id,))
    conn.commit()
