from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import datetime, timezone
from threading import Event

from . import database as db, pasta_pessoal
from . import entrada as assistente, servidor_routes, versao_combinada
from .pasta_servidor import ID_DE_PERFIL, PastaServidor
from .settings_store import load_settings

logger = logging.getLogger("cloakbrowser.manager.catalogo")

PASTA = "comum/catalogo"
NAO_VIAJA = {"user_data_dir", "sort_order", "updated_at"}
NAO_MUDA_NA_LINHA = NAO_VIAJA | {"id", "created_at", "origin_os", "archived_at", "name"}
PADRAO = {"trava": None, "novo": False, "criado_em_mac": None, "nome_repetido": False, "aguardando_envio": False}

_travas: dict[str, dict | None] = {}


def ligado() -> bool:
    return versao_combinada.ligado(load_settings())


def subida_ativa() -> bool:
    return ligado() and assistente.estado_guardado(load_settings()) == assistente.CONCLUIDA


def _tabela(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS catalogo_local ("
        "profile_id TEXT PRIMARY KEY, criado_em_mac TEXT, revisao TEXT, "
        "baixado INTEGER NOT NULL DEFAULT 1)"
    )


def _ler_local(perfil_id: str) -> dict | None:
    with db.get_db() as conn:
        _tabela(conn)
        linha = conn.execute("SELECT * FROM catalogo_local WHERE profile_id = ?", (perfil_id,)).fetchone()
    return dict(linha) if linha else None


def _locais() -> dict[str, dict]:
    with db.get_db() as conn:
        _tabela(conn)
        return {linha["profile_id"]: dict(linha) for linha in conn.execute("SELECT * FROM catalogo_local").fetchall()}


def _gravar_local(perfil_id: str, **campos) -> None:
    atual = _ler_local(perfil_id) or {"profile_id": perfil_id, "criado_em_mac": None, "revisao": None, "baixado": 1}
    atual.update(campos)
    with db.get_db() as conn:
        _tabela(conn)
        conn.execute(
            "INSERT OR REPLACE INTO catalogo_local (profile_id, criado_em_mac, revisao, baixado) VALUES (?, ?, ?, ?)",
            (perfil_id, atual["criado_em_mac"], atual["revisao"], atual["baixado"]),
        )
        conn.commit()


def sem_envio() -> list[dict]:
    locais = _locais()
    with db.get_db() as conn:
        privados = {r[0] for r in conn.execute("SELECT profile_id FROM personal_profiles")}
    return [perfil for perfil in db.list_profiles() if perfil["id"] not in privados and locais.get(perfil["id"], {}).get("revisao") is None]


def aguardando_envio(perfil_id: str) -> bool:
    if not subida_ativa() or pasta_pessoal.privado(perfil_id) or db.get_profile(perfil_id) is None:
        return False
    return (_ler_local(perfil_id) or {}).get("revisao") is None


def marcar_baixado(perfil_id: str) -> None:
    _gravar_local(perfil_id, baixado=1)


def _definir_arquivado(perfil_id: str, quando: str | None) -> None:
    with db.get_db() as conn:
        conn.execute("UPDATE profiles SET archived_at = ? WHERE id = ?", (quando, perfil_id))
        conn.commit()


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def publicar(pasta: PastaServidor, perfil_id: str, mac: str) -> None:
    linha = db.get_profile(perfil_id)
    if linha is None or pasta_pessoal.privado(perfil_id):
        return
    existente = entrada_do_servidor(pasta, perfil_id)
    if existente and existente.get("excluido"):
        raise ValueError("Perfil excluído permanentemente.")
    local = _ler_local(perfil_id) or {}
    origem = local.get("criado_em_mac") or mac
    revisao = _agora()
    entrada = {
        "id": perfil_id,
        "criado_em_mac": origem,
        "arquivado_por": mac if linha["archived_at"] else None,
        "revisao": revisao,
        "perfil": {chave: valor for chave, valor in linha.items() if chave not in NAO_VIAJA},
    }
    pasta.gravar_registro(f"{PASTA}/{perfil_id}.json", json.dumps(entrada).encode())
    _gravar_local(perfil_id, criado_em_mac=origem, revisao=revisao)


def entrada_do_servidor(pasta: PastaServidor, perfil_id: str) -> dict | None:
    dados = pasta.ler_registro(f"{PASTA}/{perfil_id}.json")
    try:
        entrada = json.loads(dados) if dados else None
    except ValueError:
        return None
    return entrada if isinstance(entrada, dict) and entrada.get("id") == perfil_id else None


def reconhecer(pasta: PastaServidor, perfil_id: str, mac: str) -> None:
    entrada = entrada_do_servidor(pasta, perfil_id)
    if entrada is None:
        publicar(pasta, perfil_id, mac)
        return
    _gravar_local(perfil_id, criado_em_mac=entrada.get("criado_em_mac"), revisao=entrada.get("revisao"))


def _entradas(pasta: PastaServidor, parar: Event | None = None) -> list[dict]:
    achadas = []
    if parar and parar.is_set():
        return []
    for nome in pasta.listar_registros(PASTA):
        if parar and parar.is_set():
            return []
        if not nome.endswith(".json") or not ID_DE_PERFIL.match(nome[:-5]):
            continue
        dados = pasta.ler_registro(f"{PASTA}/{nome}")
        try:
            entrada = json.loads(dados) if dados else None
        except ValueError:
            continue
        if isinstance(entrada, dict) and entrada.get("id") == nome[:-5] and (entrada.get("excluido") is True or isinstance(entrada.get("perfil"), dict)):
            achadas.append(entrada)
    return achadas


def _criar_linha(entrada: dict) -> None:
    perfil = entrada["perfil"]
    campos = {k: v for k, v in perfil.items() if k not in NAO_VIAJA | {"id", "name", "fingerprint_seed", "archived_at"}}
    db.create_profile(perfil["name"], perfil["fingerprint_seed"], profile_id=entrada["id"], **campos)
    if perfil.get("archived_at"):
        _definir_arquivado(entrada["id"], perfil["archived_at"])
    _gravar_local(entrada["id"], criado_em_mac=entrada.get("criado_em_mac"), revisao=entrada.get("revisao"), baixado=0)


def _atualizar_linha(entrada: dict) -> None:
    perfil = entrada["perfil"]
    campos = {k: v for k, v in perfil.items() if k not in NAO_MUDA_NA_LINHA}
    db.update_profile(entrada["id"], name=perfil["name"], **campos)
    _definir_arquivado(entrada["id"], perfil.get("archived_at"))
    _gravar_local(entrada["id"], criado_em_mac=entrada.get("criado_em_mac"), revisao=entrada.get("revisao"))


def _aplicar(entrada: dict, pendente: Callable[[str], bool]) -> None:
    perfil_id = entrada["id"]
    if entrada.get("excluido") is True:
        from .lixeira import registrar_exclusao
        if db.get_profile(perfil_id) and not pendente(perfil_id):
            with db.get_db() as conn:
                registrar_exclusao(conn, perfil_id)
                conn.commit()
        return
    if db.get_profile(perfil_id) is None:
        _criar_linha(entrada)
        return
    local = _ler_local(perfil_id) or {}
    if local.get("revisao") is None:
        return
    if local.get("revisao") != entrada.get("revisao") and not pendente(perfil_id):
        _atualizar_linha(entrada)


def conferir(pasta: PastaServidor, pendente: Callable[[str], bool], parar: Event | None = None) -> None:
    for entrada in _entradas(pasta, parar):
        if parar and parar.is_set():
            return
        try:
            _aplicar(entrada, pendente)
        except (KeyError, TypeError, ValueError) as erro:
            logger.warning("Perfil %s: entrada do catálogo ignorada: %s", entrada.get("id"), erro)
    travas = {}
    for perfil_id, _nome in db.profile_names():
        if parar and parar.is_set():
            return
        trava = pasta.ler_trava(perfil_id)
        travas[perfil_id] = None if trava is None else {"mac": trava.mac, "desde": trava.desde}
    _travas.clear()
    _travas.update(travas)


def extras_de(perfis: list[dict]) -> dict[str, dict]:
    if not ligado():
        return {perfil["id"]: dict(PADRAO) for perfil in perfis}
    meu_mac = servidor_routes.nome_deste_mac()
    locais = _locais()
    subindo = subida_ativa()
    contagem: dict[str, int] = {}
    for _id, nome in db.profile_names():
        chave = nome.strip().casefold()
        contagem[chave] = contagem.get(chave, 0) + 1
    extras = {}
    for perfil in perfis:
        local = locais.get(perfil["id"], {})
        trava = _travas.get(perfil["id"])
        origem = local.get("criado_em_mac")
        extras[perfil["id"]] = {
            "trava": trava if trava and trava["mac"] != meu_mac else None,
            "novo": local.get("baixado", 1) == 0 and origem != meu_mac,
            "criado_em_mac": origem,
            "nome_repetido": contagem.get(perfil["name"].strip().casefold(), 0) > 1,
            "aguardando_envio": subindo and local.get("revisao") is None,
        }
    return extras
