from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import HTTPException

from . import (
    aquecimento,
    aquecimento_cronograma,
    aquecimento_marca,
    aquecimento_tentativas,
    gastos_de_api,
    lote_notas,
    servidor_routes,
)
from . import database as db
from .aquecimento_email import EmailDoPerfil
from .browser_instance import browser_mgr
from .opcoes_lote import OpcoesLote

logger = logging.getLogger("cloakbrowser.manager.lote")

ESPERA_DE_VAGA = 600.0
PASSO_DA_VAGA = 15.0
DIAS_SEM_AQUECER = 7
EM_USO = "Este perfil está em uso por"
PARADO = "Parado antes de chegar neste perfil. Ele não foi aquecido."
SEM_PERFIS = "Escolha pelo menos um perfil para aquecer."
ARQUIVADO = "Perfil arquivado não entra no lote."
FALHA = "Não consegui aquecer este perfil."
SEM_VAGA_FINAL = (
    "A licença ficou sem vaga por 10 minutos, então este perfil não foi aquecido. "
    "Feche um perfil aberto e aqueça de novo."
)
FINAIS = ("contou", "nao_contou", "pulado", "erro", "pausado")
VALIDADE_DA_CONTAGEM = 60.0
ENCERRAR_EM = 12.0


@dataclass
class Item:
    perfil_id: str
    nome: str
    estado: str = "na_fila"
    mensagem: str = ""
    motivo: str | None = None
    tentativas: int = 0
    agendado: bool = False
    opcoes: OpcoesLote | None = None
    email: EmailDoPerfil | None = field(default=None, repr=False)
    notas: dict = field(default_factory=dict)
    conta: str | None = field(default_factory=gastos_de_api.conta_atual, repr=False)


@dataclass
class Lote:
    itens: dict[str, Item] = field(default_factory=dict)
    parar_depois: bool = False
    parar_agora: bool = False
    fechando: bool = False
    cortado: bool = False
    terminou: bool = False
    atual: str | None = None
    acordar: asyncio.Event = field(default_factory=asyncio.Event)
    tarefa: asyncio.Task | None = None
    outro: tuple[float, int | None] | None = None

    def parou(self) -> bool:
        return self.parar_depois or self.parar_agora

    def tira_do_dia(self) -> bool:
        return self.parar_agora and not self.fechando


_lote: Lote | None = None


def _notificar(texto: str) -> None:
    if sys.platform != "darwin":
        return
    roteiro = ["on run argv", "display notification (item 1 of argv) with title (item 2 of argv)", "end run"]
    comando = ["osascript", *[parte for linha in roteiro for parte in ("-e", linha)], texto, "Aquecimento"]
    try:
        subprocess.run(comando, check=False, timeout=10, capture_output=True)
    except (OSError, subprocess.SubprocessError) as erro:
        logger.warning("Não consegui mostrar a notificação do lote: %s", erro)


def _contagem(lote: Lote) -> dict[str, int]:
    estados = [item.estado for item in lote.itens.values()]
    return {
        "contaram": estados.count("contou"),
        "nao_contaram": estados.count("nao_contou"),
        "pulados": estados.count("pulado"),
        "pausados": estados.count("pausado"),
        "erros": estados.count("erro"),
    }


def _frase_do_fim(lote: Lote) -> str:
    c = _contagem(lote)
    partes = [f"{c['contaram']} contaram"]
    if c["nao_contaram"]:
        partes.append(f"{c['nao_contaram']} não contaram")
    if c["pulados"]:
        partes.append(f"{c['pulados']} pulado" + ("s" if c["pulados"] > 1 else ""))
    if c["erros"]:
        partes.append(f"{c['erros']} com erro")
    if c["pausados"]:
        partes.append(f"{c['pausados']} sem aquecer porque o lote parou")
    return "Lote terminou: " + ", ".join(partes)


def _json_do_item(item: Item, lote: Lote) -> dict:
    andamento = aquecimento.estado(item.perfil_id)["andamento"] if item.estado == "aquecendo" else None
    estado = "pausado" if item.estado == "na_fila" and lote.parou() else item.estado
    return {
        "perfil_id": item.perfil_id,
        "nome": item.nome,
        "estado": estado,
        "mensagem": item.mensagem,
        "motivo": item.motivo,
        "tentativas": item.tentativas,
        "andamento": andamento,
        **({"opcoes": item.opcoes.model_dump(exclude=set() if item.opcoes.usar_email else {"usar_email"})} if item.opcoes else {}),
    }


def em_andamento() -> bool:
    lote = _lote
    return lote is not None and not lote.terminou


def estado() -> dict:
    lote = _lote
    if lote is None:
        return {"existe": False, "ativo": False, "itens": []}
    itens = [_json_do_item(item, lote) for item in lote.itens.values()]
    return {
        "existe": True,
        "ativo": not lote.terminou,
        "terminou": lote.terminou,
        "total": len(itens),
        "feitos": sum(1 for item in lote.itens.values() if item.estado in FINAIS),
        "atual": next((i for i in itens if i["perfil_id"] == lote.atual), None),
        "parar_depois": lote.parar_depois,
        "parar_agora": lote.parar_agora,
        "contagem": _contagem(lote),
        "resumo": _frase_do_fim(lote) if lote.terminou else None,
        "avisos": lote_notas.agrupar(lote.itens.values()),
        "itens": itens,
    }


def frios(dias: int = DIAS_SEM_AQUECER) -> list[str]:
    limite = (aquecimento_marca.hoje() - timedelta(days=dias)).isoformat()
    escolhidos = []
    for perfil in db.list_profiles():
        if perfil.get("archived_at"):
            continue
        ultimo = aquecimento_marca.marca(perfil["id"])["ultimo"]
        if ultimo is None or ultimo <= limite:
            escolhidos.append(perfil["id"])
    return escolhidos


def _validar(ids: list[str], tolerante: bool = False) -> list[dict]:
    if not ids:
        raise HTTPException(400, SEM_PERFIS)
    perfis = []
    for perfil_id in dict.fromkeys(ids):
        perfil = db.get_profile(perfil_id)
        fora = perfil is None or perfil.get("archived_at")
        if fora and tolerante:
            continue
        if perfil is None:
            raise HTTPException(404, "Perfil não encontrado.")
        if fora:
            raise HTTPException(409, ARQUIVADO)
        perfis.append(perfil)
    return perfis


def iniciar(ids: list[str], agendado: bool = False, *, opcoes: OpcoesLote | None = None,
            emails: dict[str, EmailDoPerfil] | None = None) -> dict:
    global _lote
    perfis = _validar(ids, tolerante=agendado)
    if not perfis:
        return estado()
    lote = _lote
    if lote is None or lote.terminou:
        lote = _lote = Lote()
    for perfil in perfis:
        item = lote.itens.get(perfil["id"])
        if item is None or item.estado in FINAIS:
            lote.itens[perfil["id"]] = Item(perfil["id"], perfil["name"], agendado=agendado, opcoes=opcoes,
                                           email=(emails or {}).get(perfil["id"]))
    if lote.tarefa is None:
        lote.tarefa = asyncio.ensure_future(_rodar(lote))
    return estado()


def parar_depois() -> dict:
    if _lote is not None and not _lote.terminou:
        _lote.parar_depois = True
        _lote.acordar.set()
    return estado()


def parar_agora() -> dict:
    lote = _lote
    if lote is not None and not lote.terminou:
        lote.parar_agora = True
        lote.acordar.set()
        if lote.atual is not None:
            aquecimento.parar(lote.atual)
    return estado()


def _proximo(lote: Lote) -> Item | None:
    if lote.parou():
        return None
    for item in lote.itens.values():
        if item.estado == "na_fila":
            return item
    for item in lote.itens.values():
        if item.estado == "pulado" and item.motivo == "outro_usuario" and item.tentativas == 1:
            item.estado, item.mensagem = "na_fila", "Tentando de novo, no fim do lote."
            return item
    return None


async def _dormir(lote: Lote, segundos: float) -> None:
    try:
        await asyncio.wait_for(lote.acordar.wait(), segundos)
    except TimeoutError:
        return


def _texto(erro: HTTPException) -> str:
    detalhe = erro.detail
    return str(detalhe.get("message", "")) if isinstance(detalhe, dict) else str(detalhe)


def _sem_vaga(erro: HTTPException) -> bool:
    detalhe = erro.detail
    return erro.status_code == 402 and isinstance(detalhe, dict) and detalhe.get("reason") == "seat_limit"


def _abertos_no_outro(lote: Lote) -> int | None:
    guardado = lote.outro
    if guardado is not None and time.monotonic() - guardado[0] < VALIDADE_DA_CONTAGEM:
        return guardado[1]
    contagem = _contar_no_outro()
    lote.outro = (time.monotonic(), contagem)
    return contagem


def _contar_no_outro() -> int | None:
    if not browser_mgr.emprestimo.ligado():
        return 0
    try:
        pasta = servidor_routes.criar_pasta_servidor()
        eu = servidor_routes.nome_deste_mac()
        return sum(1 for p in db.list_profiles() if (t := pasta.ler_trava(p["id"])) is not None and t.mac != eu)
    except Exception as erro:  # noqa: BLE001
        logger.warning("Não consegui contar os perfis abertos no outro Mac: %s", erro)
        return None


async def _texto_da_vaga(lote: Lote) -> str:
    aqui = len(browser_mgr.running)
    outro = await asyncio.to_thread(_abertos_no_outro, lote)
    onde = f"{aqui} neste Mac" + ("" if outro is None else f", {outro} no outro")
    total = aqui + (outro or 0)
    plural = total != 1
    return (
        f"A licença está sem vaga: {total} navegador{'es' if plural else ''} aberto{'s' if plural else ''} "
        f"({onde}). Esperando uma vaga, por até 10 minutos."
    )


def _parar_este(item: Item) -> None:
    item.estado, item.motivo, item.mensagem = "pausado", "parado", PARADO


def _recusar(item: Item, erro: HTTPException) -> None:
    texto = _texto(erro)
    item.motivo = None
    if erro.status_code == 409 and texto.startswith(EM_USO):
        fim = "Tento de novo no fim do lote." if item.tentativas < 2 else "Continua em uso; o lote nunca força a liberação."
        item.estado, item.motivo, item.mensagem = "pulado", "outro_usuario", f"{texto} {fim}"
    elif erro.status_code in (400, 409) and "proxy" in texto.lower():
        item.estado, item.motivo, item.mensagem = "pulado", "proxy", texto
    elif _sem_vaga(erro):
        item.estado, item.motivo, item.mensagem = "erro", "sem_vaga", SEM_VAGA_FINAL
    else:
        item.estado, item.mensagem = "erro", texto or FALHA


async def _iniciar_o_aquecimento(lote: Lote, item: Item) -> bool:
    if item.agendado:
        motivo = await asyncio.to_thread(aquecimento_cronograma.motivo_para_nao_aquecer, item.perfil_id, fresco=True)
        if motivo:
            item.estado, item.motivo, item.mensagem = "pulado", "cronograma", motivo
            return False
    limite = time.monotonic() + ESPERA_DE_VAGA
    while True:
        try:
            with gastos_de_api.da_conta(item.conta):
                if item.email:
                    await aquecimento.iniciar(item.perfil_id, opcoes=item.opcoes, email=item.email)
                elif item.opcoes:
                    await aquecimento.iniciar(item.perfil_id, opcoes=item.opcoes)
                else:
                    await aquecimento.iniciar(item.perfil_id)
            item.estado, item.mensagem = "aquecendo", ""
            return True
        except HTTPException as erro:
            if not _sem_vaga(erro) or time.monotonic() >= limite:
                _recusar(item, erro)
                return False
            item.estado, item.mensagem = "esperando_vaga", await _texto_da_vaga(lote)
            await _dormir(lote, PASSO_DA_VAGA)
            if lote.parou():
                _parar_este(item)
                return False
        except Exception:
            logger.exception("Lote: não consegui aquecer o perfil %s", item.perfil_id)
            item.estado, item.mensagem = "erro", FALHA
            return False


async def _aquecer(lote: Lote, item: Item) -> None:
    item.tentativas += 1
    item.estado, item.mensagem, item.motivo, item.notas = "aquecendo", "", None, {}
    lote.atual = item.perfil_id
    try:
        if not await _iniciar_o_aquecimento(lote, item):
            return
        if item.agendado:
            await _gravar_o_dia(item.perfil_id)
        if lote.parar_agora:
            aquecimento.parar(item.perfil_id)
        resultado = await aquecimento.esperar_fim(item.perfil_id)
        item.estado = "contou" if resultado["contou"] else "nao_contou"
        item.mensagem = resultado["mensagem"]
        item.notas = aquecimento.notas_do_fim(item.perfil_id)
    finally:
        lote.atual = None
        await _anotar_tentativa(lote, item)


async def _anotar_tentativa(lote: Lote, item: Item, enviar: bool = True) -> None:
    fez_a_tentativa = item.estado in ("contou", "nao_contou", "erro") or (item.estado == "pulado" and item.motivo == "proxy")
    if (item.agendado and fez_a_tentativa) or (lote.tira_do_dia() and item.estado in ("nao_contou", "pausado")):
        await _gravar_o_dia(item.perfil_id, enviar)


async def _gravar_o_dia(perfil_id: str, enviar: bool = True) -> None:
    aquecimento_tentativas.registrar(perfil_id)
    if enviar:
        await asyncio.to_thread(aquecimento_tentativas.enviar_pendentes)


async def _fechar_o_que_sobrou(lote: Lote) -> None:
    for item in lote.itens.values():
        if item.estado == "na_fila":
            _parar_este(item)
            await _anotar_tentativa(lote, item, enviar=False)
        elif item.estado == "pulado" and item.motivo == "outro_usuario" and item.tentativas == 1:
            item.mensagem = "Com o outro usuário. O lote parou antes de tentar de novo."
            if lote.tira_do_dia():
                await _gravar_o_dia(item.perfil_id, enviar=False)
    if not lote.cortado:
        await asyncio.to_thread(aquecimento_tentativas.enviar_pendentes)


async def _rodar(lote: Lote) -> None:
    try:
        while (item := _proximo(lote)) is not None:
            try:
                await _aquecer(lote, item)
            except Exception:
                logger.exception("Lote: falha inesperada no perfil %s", item.perfil_id)
                item.estado, item.mensagem = "erro", FALHA
    finally:
        await _fechar_o_que_sobrou(lote)
        lote.atual = None
        lote.terminou = True
        await asyncio.to_thread(_notificar, _frase_do_fim(lote))


async def fechar() -> None:
    lote = _lote
    if lote is None or lote.terminou or lote.tarefa is None:
        return
    lote.fechando = not lote.parar_agora
    parar_agora()
    try:
        await asyncio.wait_for(asyncio.shield(lote.tarefa), ENCERRAR_EM)
    except (TimeoutError, asyncio.CancelledError):
        lote.cortado = True
        lote.tarefa.cancel()
        await asyncio.gather(lote.tarefa, return_exceptions=True)
