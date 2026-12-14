import asyncio
import json
import logging
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException

from . import catalogo, database as db, pasta_pessoal, servidor_routes
from .browser_instance import browser_mgr
from .browser_manager import ProfileBusyError
from .pasta_servidor import ID_DE_PERFIL

logger = logging.getLogger(__name__)
PRAZO = timedelta(days=60)


def registrar_exclusao(conn, pid):
    conn.execute("CREATE TABLE IF NOT EXISTS limpeza_perfis (id TEXT PRIMARY KEY)")
    conn.execute("INSERT OR IGNORE INTO limpeza_perfis VALUES (?)", (pid,))
    conn.execute("DELETE FROM profiles WHERE id=?", (pid,))


def limpar_arquivos(pid):
    if not ID_DE_PERFIL.fullmatch(pid):
        raise ValueError("Identificador de perfil inválido")
    raiz = Path(db.DATA_DIR).resolve()
    for pasta in ("profiles", "profile-home", "artifacts", "branding", "infoprodutos", "servidor/envio"):
        pai = raiz / pasta
        if pai.resolve() != pai:
            raise OSError("Diretório de perfis redirecionado")
        alvo = pai / pid
        if alvo.is_symlink():
            alvo.unlink()
        elif alvo.exists():
            shutil.rmtree(alvo)
    with db.get_db() as conn:
        conn.execute("DELETE FROM limpeza_perfis WHERE id=?", (pid,))
        conn.commit()


def excluir(pid, limite=None):
    if not ID_DE_PERFIL.fullmatch(pid):
        raise HTTPException(404, "Perfil não encontrado.")
    compartilhado = catalogo.ligado() and not pasta_pessoal.privado(pid)
    with db.get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        perfil = conn.execute("SELECT archived_at FROM profiles WHERE id=?", (pid,)).fetchone()
        if not perfil:
            raise HTTPException(404, "Perfil não encontrado.")
        data = perfil[0]
        if not data:
            raise HTTPException(409, "O perfil precisa estar na lixeira.")
        if limite and datetime.fromisoformat(data) >= limite:
            return
        if compartilhado:
            pasta = servidor_routes.criar_pasta_servidor()
            mac = servidor_routes.nome_deste_mac()
            try:
                pasta.pegar_trava(pid, mac)
                try:
                    entrada = catalogo.entrada_do_servidor(pasta, pid)
                    if entrada and not entrada.get("excluido") and entrada["perfil"].get("archived_at") != data:
                        raise HTTPException(409, "O perfil mudou em outro dispositivo. Atualize a lixeira.")
                    marca = json.dumps({"id": pid, "excluido": True}).encode()
                    pasta.gravar_registro(f"{catalogo.PASTA}/{pid}.json", marca)
                finally:
                    pasta.soltar_trava(pid, mac)
            except HTTPException:
                raise
            except Exception as erro:
                raise servidor_routes._traduzir(erro) from erro
        registrar_exclusao(conn, pid)
        conn.commit()
    limpar_arquivos(pid)


async def apagar(pid, limite=None):
    try:
        async with browser_mgr.hold_stopped(pid):
            await asyncio.to_thread(excluir, pid, limite)
    except ProfileBusyError as erro:
        raise HTTPException(409, "O perfil está em uso.") from erro


async def verificar(agora=None):
    limite = (agora or datetime.now(timezone.utc)) - PRAZO
    with db.get_db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS limpeza_perfis (id TEXT PRIMARY KEY)")
        pendentes = conn.execute("SELECT id FROM limpeza_perfis").fetchall()
        vencidos = conn.execute("SELECT id FROM profiles WHERE julianday(archived_at) < julianday(?)",
                                (limite.isoformat(),)).fetchall()
    for linha in pendentes:
        try:
            await asyncio.to_thread(limpar_arquivos, linha[0])
        except OSError:
            logger.exception("Falha ao limpar arquivos do perfil %s", linha[0])
    for linha in vencidos:
        try:
            await apagar(linha[0], limite)
        except Exception:
            logger.exception("Falha ao expirar perfil %s", linha[0])


async def manter():
    while True:
        try:
            await verificar()
        except Exception:
            logger.exception("Falha na verificação da lixeira")
        await asyncio.sleep(3600)
