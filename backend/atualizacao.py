from __future__ import annotations

import asyncio
import logging
import os
import shutil
import signal
import sys
import time

import httpx
from fastapi import HTTPException

from . import atualizacao_mac as mac
from . import atualizacao_release as release
from . import canais_atualizacao as canais
from . import database as db
from . import lote, servidor_routes, versao_combinada
from .atualizacao_release import AtualizacaoRecusada
from .servidor_transporte import ErroDeTransporte
from .settings_store import load_settings, save_settings

logger = logging.getLogger("cloakbrowser.manager.atualizacao")

CHAVE = "atualizacao_automatica"
INTERVALO = 600.0
PASSO = 30.0
PRIMEIRA = 20.0
AVISO_ANTES_DE_REINICIAR = 8.0
ESPERA_DE_ERRO = 1800.0
ESPERA_DEFINITIVA = 6 * 3600.0

SO_NO_APP = (
    "Há um Manager novo ({versao}), mas esta cópia não é o app instalado no Mac. "
    "Atualize à mão pela página da versão."
)
RECUSA_DO_NOVO = "O perfil não foi aberto. O Manager está se atualizando e reabre sozinho em instantes."

_estado: dict = {}
_tranca = asyncio.Lock()
_tentar_depois: dict[str, float] = {}
_pronta: str | None = None
_aplicando = False
_repetindo = False
_tarefa: asyncio.Task | None = None
_oferta: canais.Oferta | None = None
_autorizada: str | None = None


def _parte(fase: str = "em_dia", versao: str | None = None, mensagem: str = "", progresso: float | None = None) -> dict:
    return {"fase": fase, "versao": versao, "mensagem": mensagem, "progresso": progresso}


def _zerar() -> None:
    global _pronta
    _pronta = None
    _estado["manager"] = _parte()
    _estado["navegador"] = _parte()


_zerar()


def automatica(guardado: dict | None = None) -> bool:
    guardado = load_settings() if guardado is None else guardado
    return guardado.get(CHAVE) is not False


def _ativa() -> bool:
    if canais.distribuido():
        return automatica() or bool(_oferta and (_oferta.obrigatoria or _autorizada == _oferta.versao))
    return versao_combinada.ligado() and automatica()


def _parar_se_desligada() -> bool:
    if _ativa():
        return False
    _zerar()
    return True


def definir_automatica(valor: bool) -> bool:
    guardado = load_settings()
    guardado[CHAVE] = bool(valor)
    save_settings(guardado)
    if not valor and not _ativa():
        _zerar()
    return automatica(guardado)


def estado() -> dict:
    return {
        "ligado": versao_combinada.ligado(),
        "distribuido": canais.distribuido(),
        "beta": canais.beta(),
        "oferta": _oferta.dados() if _oferta else None,
        "instalavel": mac.app_instalado() is not None,
        "conferindo": _tranca.locked() or bool(_tarefa and not _tarefa.done()),
        "automatica": automatica(),
        "aplicando": _aplicando,
        "manager": dict(_estado["manager"]),
        "navegador": dict(_estado["navegador"]),
    }


def reiniciando() -> bool:
    return _aplicando


def frase_da_recusa(peca: str) -> str | None:
    atual = _estado[peca]
    if atual["fase"] in ("baixando", "pronta", "aplicando"):
        return atual["mensagem"]
    return None


def _marcar(peca: str, fase: str, versao: str | None = None, mensagem: str = "", progresso: float | None = None) -> None:
    _estado[peca] = _parte(fase, versao, mensagem, progresso)


def motivo_de_espera() -> str | None:
    from .browser_instance import browser_mgr

    perfis = [perfil["id"] for perfil in db.list_profiles()]
    emprestimo = browser_mgr.emprestimo
    if any(browser_mgr.is_active(perfil) or emprestimo.ocupado(perfil) for perfil in perfis):
        return "há perfil aberto"
    tarefa = getattr(browser_mgr, "_auto_launch_task", None)
    if tarefa is not None and not tarefa.done() and not _repetindo:
        return "os perfis do início ainda estão abrindo"
    if lote.estado().get("ativo"):
        return "há um lote de aquecimento andando"
    if emprestimo.encerrando or emprestimo.subida.ativa() or emprestimo.pendentes():
        return "há perfil sendo enviado ao servidor"
    return None


def _esperando(versao: str, motivo: str) -> str:
    return (
        f"O Manager {versao} já está baixado e conferido. Ele entra quando os perfis fecharem "
        f"({motivo}); nenhum perfil aberto é fechado por isso."
    )


def _liberado(chave: str, forcar: bool) -> bool:
    return forcar or time.monotonic() >= _tentar_depois.get(chave, 0.0)


def _adiar(chave: str, erro: AtualizacaoRecusada) -> None:
    _tentar_depois[chave] = time.monotonic() + (ESPERA_DEFINITIVA if erro.definitiva else ESPERA_DE_ERRO)


def _preparar(alvo: str, app, progresso) -> None:
    mac.limpar_restos(app, manter=alvo)
    novo = mac.app_novo(app, alvo)
    if mac.ja_falhou(app, alvo):
        raise AtualizacaoRecusada(
            f"O Manager {alvo} já foi tentado neste Mac e não abriu; o Manager antigo voltou. "
            "Não tento de novo essa versão: quando sair uma mais nova, ela entra.",
            definitiva=True,
        )
    if novo.is_dir():
        shutil.rmtree(novo.parent)
    dmg = mac.pasta_de_trabalho(app) / "baixado" / f"{alvo}.dmg"
    try:
        with httpx.Client() as cliente:
            lancamento = release.lancamento_da_versao(alvo, cliente)
            release.baixar_conferido(lancamento, dmg, cliente, progresso)
        mac.extrair_do_dmg(dmg, novo)
        mac.conferir_app(novo, alvo)
    except BaseException:
        shutil.rmtree(novo.parent, ignore_errors=True)
        raise
    finally:
        dmg.unlink(missing_ok=True)


def _andamento(alvo: str):
    def ao_andar(lidos: int, total: int) -> None:
        fracao = lidos / total if total else None
        _marcar("manager", "baixando", alvo, f"Baixando o Manager {alvo} sozinho.", fracao)

    return ao_andar


async def _preparar_manager(alvo: str, forcar: bool) -> bool:
    global _pronta
    app = mac.app_instalado()
    if app is None:
        _marcar("manager", "indisponivel", alvo, SO_NO_APP.format(versao=alvo))
        return False
    if not _liberado(f"manager:{alvo}", forcar):
        return _pronta == alvo
    _marcar("manager", "baixando", alvo, f"Baixando o Manager {alvo} sozinho.", 0.0)
    try:
        mac.conferir_instalacao(app)
        await asyncio.to_thread(_preparar, alvo, app, _andamento(alvo))
    except AtualizacaoRecusada as erro:
        _adiar(f"manager:{alvo}", erro)
        _marcar("manager", "erro", alvo, erro.mensagem)
        return False
    except Exception as erro:
        logger.warning("A atualização do Manager %s falhou: %s", alvo, erro, exc_info=True)
        _tentar_depois[f"manager:{alvo}"] = time.monotonic() + ESPERA_DE_ERRO
        _marcar("manager", "erro", alvo, f"Não consegui preparar o Manager {alvo} ({erro}). O Manager tenta de novo.")
        return False
    if _parar_se_desligada():
        return False
    _pronta = alvo
    return True


def _sair() -> None:
    from .main import app

    servidor = getattr(app.state, "uvicorn_server", None)
    if servidor is not None:
        servidor.should_exit = True
    else:
        os.kill(os.getpid(), signal.SIGTERM)


async def tentar_aplicar() -> bool:
    global _aplicando, _pronta
    alvo = _pronta
    app = mac.app_instalado()
    if alvo is None or app is None or _aplicando:
        return False
    if _parar_se_desligada():
        return False
    motivo = await asyncio.to_thread(motivo_de_espera)
    if motivo:
        _marcar("manager", "pronta", alvo, _esperando(alvo, motivo))
        return False
    _aplicando = True
    try:
        _marcar("manager", "aplicando", alvo, f"O Manager vai reiniciar agora para entrar na versão {alvo}.")
        await asyncio.sleep(AVISO_ANTES_DE_REINICIAR)
        if _parar_se_desligada():
            _aplicando = False
            return False
        motivo = await asyncio.to_thread(motivo_de_espera)
        if motivo:
            _aplicando = False
            _marcar("manager", "pronta", alvo, _esperando(alvo, motivo))
            return False
        await asyncio.to_thread(mac.aplicar, app, mac.app_novo(app, alvo), os.getpid())
        _sair()
        return True
    except Exception as erro:
        logger.warning("Não consegui trocar o Manager por %s: %s", alvo, erro, exc_info=True)
        _aplicando = False
        _pronta = None
        _tentar_depois[f"manager:{alvo}"] = time.monotonic() + ESPERA_DE_ERRO
        _marcar("manager", "erro", alvo, f"Não consegui trocar o Manager pela versão {alvo} ({erro}).")
        return False


def _alvo_do_manager(local: str, combinada, ultimo: str | None) -> str | None:
    candidatos = [v for v in (combinada.manager if combinada else None, ultimo) if release.mais_nova(v, local)]
    return max(candidatos, key=release.ordem, default=None)


def _ultimo_lancamento() -> str | None:
    try:
        with httpx.Client() as cliente:
            achado = release.ultimo_lancamento(cliente)
    except AtualizacaoRecusada as erro:
        logger.info("Não consegui ver o último lançamento: %s", erro.mensagem)
        return None
    return achado.versao if achado else None


def _ler_combinada():
    combinada, _ = versao_combinada.ler_do_servidor()
    return combinada


def _recombinar(combinada) -> bool:
    local_manager = versao_combinada.versao_do_manager()
    local_navegador = versao_combinada.navegador_local()
    if combinada is None or not local_navegador or versao_combinada.tier_da_licenca() == "none":
        return False
    if "-teste." in local_manager or not release.mais_nova(local_manager, combinada.manager):
        return False
    if local_navegador != combinada.navegador:
        return False
    try:
        versao_combinada.combinar(servidor_routes.criar_pasta_servidor(), servidor_routes.nome_deste_mac(), False)
    except (HTTPException, ErroDeTransporte, OSError) as erro:
        logger.info("Não consegui gravar a versão combinada nova: %s", erro)
        return False
    return True


async def _cuidar_do_navegador(combinada, forcar: bool) -> None:
    local = versao_combinada.navegador_local()
    if combinada is None or local == combinada.navegador:
        _marcar("navegador", "em_dia")
        return
    tier = versao_combinada.tier_da_licenca()
    if tier != "pro":
        _marcar("navegador", "sem_chave", combinada.navegador, versao_combinada.SEM_CHAVE_PRO)
        return
    if local and not versao_combinada._mais_nova(combinada.navegador, local):
        _marcar("navegador", "em_dia")
        return
    chave = f"navegador:{combinada.navegador}"
    if not _liberado(chave, forcar):
        return
    mensagem = f"Baixando o navegador {combinada.navegador} sozinho, pelo caminho oficial. Perfis abertos seguem como estão."
    if _parar_se_desligada():
        return
    _marcar("navegador", "baixando", combinada.navegador, mensagem)
    try:
        await asyncio.to_thread(lambda: versao_combinada.baixar_combinado(servidor_routes.criar_pasta_servidor()))
    except Exception as erro:
        logger.warning("Não foi possível baixar a versão combinada", exc_info=True)
        detalhe = erro.detail if isinstance(erro, HTTPException) else str(erro)
        _tentar_depois[chave] = time.monotonic() + ESPERA_DE_ERRO
        _marcar("navegador", "erro", combinada.navegador, f"Não consegui baixar o navegador {combinada.navegador}: {detalhe}")
        return
    _marcar("navegador", "em_dia")


def _vigiar_atraso(combinada) -> None:
    if versao_combinada.tier_da_licenca() == "none":
        return
    ultimo = versao_combinada._procurar(versao_combinada.ultimo_navegador, lambda novo: True)
    versao_combinada.atraso_do_navegador(combinada, ultimo, versao_combinada.navegador_local())


def mudar_beta(valor: bool) -> dict:
    global _oferta, _autorizada
    if _tranca.locked() or _aplicando or (_tarefa and not _tarefa.done()):
        raise HTTPException(409, "Aguarde a conferência ou instalação terminar.")
    canais.guardar_beta(valor)
    _oferta = _autorizada = None
    _zerar_manager()
    return pedir_conferencia()


def instalar(versao: str) -> dict:
    global _autorizada
    if not canais.distribuido() or not _oferta or versao != _oferta.versao or not mac.app_instalado():
        raise HTTPException(409, "Versão indisponível. Confira novamente.")
    if _tranca.locked() or _aplicando or _pronta or (_tarefa and not _tarefa.done()):
        raise HTTPException(409, "Já existe uma conferência ou instalação em andamento.")
    _autorizada = versao
    return pedir_conferencia()


def _consultar() -> canais.Oferta | None:
    with httpx.Client() as cliente:
        return canais.consultar(cliente, canais.beta(), sys.platform)


async def _ciclo_distribuido(forcar: bool) -> None:
    global _oferta, _autorizada
    if _pronta:
        await tentar_aplicar()
        return
    local = versao_combinada.versao_do_manager()
    if not release.versao_valida(local):
        _marcar("manager", "indisponivel", mensagem="Esta instalação não tem versão identificável.")
        return
    try:
        nova = await asyncio.to_thread(_consultar)
    except (AtualizacaoRecusada, ValueError, TypeError, AttributeError):
        _marcar("manager", "erro", mensagem="Não consegui conferir o canal Clocap. Tente novamente.")
        return
    _oferta = nova if nova and release.mais_nova(nova.versao, local) else None
    if not _oferta or _oferta.versao != _autorizada:
        _autorizada = None
    if _oferta and _oferta.versao != _estado["manager"]["versao"]:
        _zerar_manager()
    if not _oferta:
        _zerar_manager()
        if not nova:
            _marcar("manager", "indisponivel", mensagem="Nenhuma publicação para este sistema.")
        return
    alvo = _oferta.versao
    if not _ativa() or not mac.app_instalado():
        _marcar("manager", "indisponivel", alvo, f"Clocap {alvo} disponível.")
        return
    if await _preparar_manager(alvo, forcar):
        await tentar_aplicar()


async def ciclo(forcar: bool = False) -> None:
    if _tranca.locked() or _aplicando:
        return
    async with _tranca:
        distribuido = canais.distribuido()
        if distribuido and (forcar or not versao_combinada.ligado() or not automatica()):
            await _ciclo_distribuido(forcar)
            return
        if not versao_combinada.ligado() or not automatica():
            _zerar()
            return
        if forcar:
            _tentar_depois.clear()
        combinada = await asyncio.to_thread(_ler_combinada)
        if _parar_se_desligada():
            return
        if await asyncio.to_thread(_recombinar, combinada):
            combinada = await asyncio.to_thread(_ler_combinada)
        await _cuidar_do_navegador(combinada, forcar)
        if _parar_se_desligada():
            return
        await asyncio.to_thread(_vigiar_atraso, combinada)
        if distribuido:
            await _ciclo_distribuido(forcar)
            return
        local = versao_combinada.versao_do_manager()
        ultimo = await asyncio.to_thread(_ultimo_lancamento)
        if _parar_se_desligada():
            return
        alvo = _alvo_do_manager(local, combinada, ultimo)
        if alvo is None:
            app = mac.app_instalado()
            if app is not None:
                await asyncio.to_thread(mac.limpar_restos, app)
            _zerar_manager()
            return
        if await _preparar_manager(alvo, forcar) and not _parar_se_desligada():
            await tentar_aplicar()


def _zerar_manager() -> None:
    global _pronta
    _pronta = None
    _estado["manager"] = _parte()


def pedir_conferencia() -> dict:
    global _tarefa
    if _tarefa is None or _tarefa.done():
        _tarefa = asyncio.get_running_loop().create_task(ciclo(forcar=True))
    return estado()


async def repetir(intervalo: float = INTERVALO, primeira: float = PRIMEIRA, passo: float = PASSO) -> None:
    global _repetindo
    _repetindo = True
    await asyncio.sleep(primeira)
    proximo = 0.0
    while True:
        agora = time.monotonic()
        try:
            if agora >= proximo:
                proximo = agora + intervalo
                await ciclo()
            elif _pronta and _ativa() and not _tranca.locked():
                async with _tranca:
                    await tentar_aplicar()
        except Exception:
            logger.exception("Atualização automática: o passo falhou")
        await asyncio.sleep(passo)
