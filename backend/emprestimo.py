from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fastapi import HTTPException

from . import artifacts, catalogo, extensions, servidor_config, servidor_routes, subida, versao_combinada
from . import database as db
from .pasta_servidor import TAG_SEPARADA, SeparadaNaoEncontrada, Trava, TravaOcupada
from .servidor_restic import Cancelado
from .servidor_transporte import ErroDeTransporte
from .settings_store import load_settings

logger = logging.getLogger("cloakbrowser.manager.emprestimo")

CANCELADO = "Abertura cancelada. A trava do perfil foi solta."
ENVIANDO_AGORA = "O Manager está enviando este perfil agora. Tente abrir de novo em instantes."
NAO_ENVIOU = "Não consegui enviar agora. O Manager tenta de novo sozinho em alguns minutos."
INTERVALO_DO_REENVIO = 180
ABERTO_AQUI = "Este perfil está aberto neste Mac. Feche-o antes de usar outra versão."
NAO_ENVIADO = (
    "Este Mac ainda tem mudanças não enviadas deste perfil. "
    "Abra e feche o perfil para enviá-las antes de usar outra versão."
)
SEM_SERVIDOR = (
    "Não consegui falar com o servidor, então o perfil não foi aberto. "
    "Confira se a rede privada está ligada e tente de novo."
)
TRAVA_PERDIDA = "A trava deste perfil mudou de mãos, então a mudança não foi publicada."
MARCA_DAS_EXTENSOES = ".sincronizado"
ENVIO_FALHOU = (
    "Não consegui enviar a mudança ao servidor. A trava continua com este Mac e o perfil fica "
    "como não enviado; confira se a rede privada está ligada e tente de novo."
)


class EmUsoPorOutroMac(HTTPException):
    def __init__(self, detalhe: str, mac: str, quando: str = ""):
        super().__init__(409, detalhe)
        self.mac = mac
        self.quando = quando


@dataclass
class Andamento:
    etapa: str = "trava"
    baixado: int = 0
    total: int = 0
    cancelar: threading.Event = field(default_factory=threading.Event)


def _arquivo_de_estado(perfil_id: str) -> Path:
    return servidor_config.pasta_do_servidor() / "emprestimo" / f"{perfil_id}.json"


def _ler_estado(perfil_id: str) -> dict:
    try:
        return json.loads(_arquivo_de_estado(perfil_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar_estado(perfil_id: str, **campos) -> None:
    arquivo = _arquivo_de_estado(perfil_id)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_name(arquivo.name + ".novo")
    try:
        provisorio.write_text(json.dumps({**_ler_estado(perfil_id), **campos}), encoding="utf-8")
        os.replace(provisorio, arquivo)
    except OSError:
        provisorio.unlink(missing_ok=True)
        raise


def _trava_gravada(estado: dict) -> Trava | None:
    gravada = estado.get("trava")
    return Trava(**gravada) if isinstance(gravada, dict) else None


def _perdeu_a_trava(minha: Trava | None, atual: Trava | None, mac: str) -> bool:
    if atual is None:
        return True
    if minha is None or not minha.desde:
        return atual.mac != mac
    return (atual.mac, atual.desde) != (minha.mac, minha.desde)


def _caminho_do_resumo(perfil_id: str) -> str:
    return f"servidor/envio/{perfil_id}/perfil.json"


def _resumo(perfil_id: str) -> dict:
    perfil = db.get_profile(perfil_id) or {}
    perfil.pop("user_data_dir", None)
    anexos = [a for a in db.list_artifacts(perfil_id) if a["state"] == "ready"]
    return {"perfil": perfil, "anexos": anexos, "extensoes": True}


def _pasta_das_extensoes(perfil_id: str) -> Path:
    return extensions.profile_home(perfil_id) / "extensions"


def _caminho_das_extensoes(perfil_id: str) -> str:
    return f"profile-home/{perfil_id}/extensions"


def _aplicar_resumo(perfil_id: str, resumo: dict) -> None:
    linha = {k: v for k, v in resumo.get("perfil", {}).items() if k != "sort_order"}
    if db.get_profile(perfil_id) is not None:
        db.update_profile(perfil_id, **linha)
    for anexo in resumo.get("anexos", []):
        if db.get_artifact(perfil_id, anexo["id"]) is None:
            db.create_artifact(
                anexo["id"],
                perfil_id,
                anexo["name"],
                anexo["size"],
                kind=anexo["kind"],
                state=anexo["state"],
                content_type=anexo.get("content_type"),
                picker_name=anexo.get("picker_name"),
            )


class Emprestimo:
    def __init__(self) -> None:
        self._andamentos: dict[str, Andamento] = {}
        self._minhas: dict[str, Trava] = {}
        self._nao_enviados: set[str] = set()
        self._abrindo: set[str] = set()
        self._reenviando: set[str] = set()
        self._guarda = threading.Lock()
        self.subida = subida.Subida(self)
        self.avisos: list[str] = []
        self.encerrando: dict | None = None

    @staticmethod
    def ligado() -> bool:
        return versao_combinada.ligado(load_settings())

    @staticmethod
    def pendente(perfil_id: str) -> bool:
        return bool(_ler_estado(perfil_id).get("pendente"))

    def andamento(self, perfil_id: str) -> dict | None:
        atual = self._andamentos.get(perfil_id)
        if atual is None:
            return None
        return {"etapa": atual.etapa, "baixado": atual.baixado, "total": atual.total}

    def minha_trava(self, perfil_id: str) -> Trava | None:
        return self._minhas.get(perfil_id)

    def cancelar(self, perfil_id: str) -> bool:
        atual = self._andamentos.get(perfil_id)
        if atual is None or atual.etapa == "abrindo":
            return False
        atual.cancelar.set()
        return True

    def ocupado(self, perfil_id: str) -> bool:
        with self._guarda:
            return perfil_id in set(self._minhas) | self._abrindo | self._reenviando

    async def pegar_e_baixar(self, perfil: dict, subindo: bool = False) -> None:
        if not self.ligado():
            return
        if not subindo:
            await self.subida.subir(perfil)
        with self._guarda:
            if perfil["id"] in self._reenviando:
                raise HTTPException(409, ENVIANDO_AGORA)
            self._abrindo.add(perfil["id"])
        atual = Andamento()
        self._andamentos[perfil["id"]] = atual
        try:
            await asyncio.to_thread(self._pegar_e_baixar, perfil, atual)
        finally:
            with self._guarda:
                self._abrindo.discard(perfil["id"])
        atual.etapa = "abrindo"

    async def enviar_e_soltar(self, perfil_id: str, propagar: bool = False) -> None:
        await self._terminar(perfil_id, self._enviar_e_soltar, propagar)

    async def publicar_e_soltar(self, perfil_id: str) -> None:
        await self._terminar(perfil_id, self._publicar_e_soltar, True)

    async def enviar_separada(self, perfil_id: str) -> None:
        await asyncio.to_thread(self._enviar_separada, perfil_id)

    async def _terminar(self, perfil_id: str, passo, propagar: bool) -> None:
        self._andamentos.pop(perfil_id, None)
        if perfil_id not in self._minhas:
            return
        try:
            await asyncio.to_thread(passo, perfil_id)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Perfil %s: não consegui enviar, a trava fica: %s", perfil_id, erro)
            if propagar:
                self._minhas.pop(perfil_id, None)
                self._nao_enviados.discard(perfil_id)
                if isinstance(erro, HTTPException):
                    raise
                raise HTTPException(502, ENVIO_FALHOU) from erro
        self._minhas.pop(perfil_id, None)
        self._nao_enviados.discard(perfil_id)

    def pendentes(self) -> list[str]:
        pasta = _arquivo_de_estado("x").parent
        if not self.ligado() or not pasta.is_dir():
            return []
        with self._guarda:
            ocupados = set(self._minhas) | self._abrindo
        ids = sorted(arquivo.stem for arquivo in pasta.glob("*.json") if arquivo.stem not in ocupados)
        return [perfil_id for perfil_id in ids if _ler_estado(perfil_id).get("pendente")]

    def estado(self) -> dict:
        return {
            "pendentes": self.pendentes(),
            "enviando": sorted(self._reenviando),
            "encerrando": self.encerrando,
            "avisos": list(self.avisos),
        }

    async def reenviar(self, perfil_id: str) -> bool:
        with self._guarda:
            if perfil_id in set(self._minhas) | self._abrindo | self._reenviando:
                return False
            self._reenviando.add(perfil_id)
        try:
            await asyncio.to_thread(self._enviar_e_soltar, perfil_id)
            return True
        except Exception as erro:  # noqa: BLE001
            logger.warning("Perfil %s: o reenvio falhou, a trava fica: %s", perfil_id, erro)
            return False
        finally:
            with self._guarda:
                self._reenviando.discard(perfil_id)

    async def varrer(self) -> None:
        for perfil_id in self.pendentes():
            await self.reenviar(perfil_id)
        self.subida.iniciar()

    async def repetir_reenvio(self, intervalo: float = INTERVALO_DO_REENVIO) -> None:
        while True:
            await asyncio.sleep(intervalo)
            if self.encerrando is None:
                try:
                    await self.varrer()
                except Exception as erro:  # noqa: BLE001
                    logger.warning("Não consegui conferir os envios pendentes: %s", erro)

    async def usar_versao(self, perfil_id: str, versao: str) -> None:
        if perfil_id in self._minhas or perfil_id in self._andamentos:
            raise HTTPException(409, ABERTO_AQUI)
        await asyncio.to_thread(self._usar_versao, perfil_id, versao)

    async def desistir(self, perfil_id: str) -> None:
        atual = self._andamentos.pop(perfil_id, None)
        if atual is not None:
            atual.cancelar.set()
        if perfil_id in self._minhas:
            await asyncio.to_thread(self._largar, perfil_id, True)

    def _pegar_e_baixar(self, perfil: dict, atual: Andamento) -> None:
        perfil_id = perfil["id"]
        mac = servidor_routes.nome_deste_mac()
        pegou = False
        try:
            pasta = servidor_routes.criar_pasta_servidor()
            estado = _ler_estado(perfil_id)
            pendente = bool(estado.get("pendente"))
            try:
                trava = pasta.pegar_trava(perfil_id, mac)
            except TravaOcupada as ocupada:
                if ocupada.trava.mac != mac:
                    raise
                trava = ocupada.trava
            except ErroDeTransporte:
                if not pendente:
                    raise
                trava = _trava_gravada(estado) or Trava(mac=mac, desde="")
            pegou = True
            self._minhas[perfil_id] = trava
            self._conferir_cancelamento(atual)
            if pendente:
                self._nao_enviados.add(perfil_id)
            else:
                self._baixar_o_que_mudou(pasta, perfil, atual)
                catalogo.marcar_baixado(perfil_id)
            _gravar_estado(perfil_id, pendente=True, so_soltar=False, trava=asdict(trava))
        except HTTPException:
            self._largar(perfil_id, pegou)
            raise
        except Cancelado as erro:
            self._largar(perfil_id, pegou)
            raise HTTPException(409, CANCELADO) from erro
        except ErroDeTransporte as erro:
            self._largar(perfil_id, pegou)
            raise HTTPException(502, SEM_SERVIDOR) from erro
        except TravaOcupada as ocupada:
            self._largar(perfil_id, pegou)
            raise EmUsoPorOutroMac(
                servidor_routes._traduzir(ocupada).detail, ocupada.trava.mac, servidor_routes._quando(ocupada.trava)
            ) from ocupada
        except Exception as erro:
            self._largar(perfil_id, pegou)
            raise servidor_routes._traduzir(erro) from erro

    def _largar(self, perfil_id: str, pegou: bool) -> None:
        if not pegou:
            return
        if perfil_id in self._nao_enviados:
            self._nao_enviados.discard(perfil_id)
            self._minhas.pop(perfil_id, None)
            return
        try:
            self._soltar_sem_enviar(perfil_id)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Perfil %s: não consegui soltar a trava: %s", perfil_id, erro)
        self._minhas.pop(perfil_id, None)

    @staticmethod
    def _conferir_cancelamento(atual: Andamento) -> None:
        if atual.cancelar.is_set():
            raise Cancelado(CANCELADO)

    def _baixar_o_que_mudou(self, pasta, perfil: dict, atual: Andamento) -> None:
        perfil_id = perfil["id"]
        versoes = pasta.versoes_normais(perfil_id)
        if not versoes:
            return
        mais_nova = versoes[-1]["versao"]
        if _ler_estado(perfil_id).get("versao") == mais_nova:
            return
        self._baixar_versao(pasta, perfil, mais_nova, atual)

    def _baixar_versao(self, pasta, perfil: dict, versao: str, atual: Andamento) -> None:
        perfil_id = perfil["id"]
        atual.etapa = "baixando"
        somado = [0, 0]
        ultimo = [0, 0]

        def progresso(baixado: int, total: int) -> None:
            ultimo[:] = [baixado, total]
            atual.baixado = somado[0] + baixado
            atual.total = somado[1] + total

        dados = pasta.ler_arquivo(perfil_id, versao, "/" + _caminho_do_resumo(perfil_id))
        resumo = json.loads(dados)
        partes = [
            (f"profiles/{perfil_id}", Path(db.user_data_dir_for(perfil_id)), True),
            (f"artifacts/{perfil_id}", artifacts.artifact_dir(perfil_id), False),
        ]
        if resumo.get("extensoes"):
            partes.append((_caminho_das_extensoes(perfil_id), _pasta_das_extensoes(perfil_id), True))
        for subpasta, destino, apagar in partes:
            ultimo[:] = [0, 0]
            pasta.baixar_parte(
                perfil_id, versao, subpasta, destino, apagar, progresso, atual.cancelar.is_set
            )
            somado[0] += ultimo[0]
            somado[1] += ultimo[1]
        _aplicar_resumo(perfil_id, resumo)
        perfil.update(db.get_profile(perfil_id) or {})
        _gravar_estado(perfil_id, versao=versao)

    def _enviar_e_soltar(self, perfil_id: str) -> None:
        mac = servidor_routes.nome_deste_mac()
        pasta = servidor_routes.criar_pasta_servidor()
        estado = _ler_estado(perfil_id)
        minha = self._minhas.get(perfil_id) or _trava_gravada(estado)
        perdeu = _perdeu_a_trava(minha, pasta.ler_trava(perfil_id), mac)
        if not estado.get("so_soltar"):
            versao = self._enviar(pasta, perfil_id, mac, (TAG_SEPARADA,) if perdeu else ())
            _gravar_estado(perfil_id, versao=versao, so_soltar=not perdeu)
        if not perdeu:
            catalogo.publicar(pasta, perfil_id, mac)
            pasta.soltar_trava(perfil_id, mac)
        _gravar_estado(perfil_id, pendente=False, so_soltar=False)

    def _enviar_separada(self, perfil_id: str) -> None:
        mac = servidor_routes.nome_deste_mac()
        pasta = servidor_routes.criar_pasta_servidor()
        self._enviar(pasta, perfil_id, mac, (TAG_SEPARADA,))
        catalogo.reconhecer(pasta, perfil_id, mac)

    def _publicar_e_soltar(self, perfil_id: str) -> None:
        if perfil_id in self._nao_enviados:
            self._enviar_e_soltar(perfil_id)
            return
        mac = servidor_routes.nome_deste_mac()
        pasta = servidor_routes.criar_pasta_servidor()
        minha = self._minhas[perfil_id]
        atual = pasta.ler_trava(perfil_id)
        if atual is None or (atual.mac, atual.desde) != (minha.mac, minha.desde):
            raise HTTPException(409, TRAVA_PERDIDA)
        catalogo.publicar(pasta, perfil_id, mac)
        _gravar_estado(perfil_id, pendente=False)
        pasta.soltar_trava(perfil_id, mac)

    @staticmethod
    def _enviar(pasta, perfil_id: str, mac: str, tags: tuple[str, ...]) -> str:
        raiz = Path(db.DATA_DIR)
        arquivo = raiz / _caminho_do_resumo(perfil_id)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(_resumo(perfil_id)), encoding="utf-8")
        Path(db.user_data_dir_for(perfil_id)).mkdir(parents=True, exist_ok=True)
        artifacts.artifact_dir(perfil_id).mkdir(parents=True, exist_ok=True)
        _pasta_das_extensoes(perfil_id).mkdir(parents=True, exist_ok=True)
        (_pasta_das_extensoes(perfil_id) / MARCA_DAS_EXTENSOES).touch()
        caminhos = [
            f"profiles/{perfil_id}",
            f"artifacts/{perfil_id}",
            _caminho_das_extensoes(perfil_id),
            _caminho_do_resumo(perfil_id),
        ]
        return pasta.enviar_dados(perfil_id, raiz, caminhos, mac, tags)

    def _usar_versao(self, perfil_id: str, versao: str) -> None:
        perfil = db.get_profile(perfil_id)
        if perfil is None:
            raise HTTPException(404, "Perfil não encontrado.")
        mac = servidor_routes.nome_deste_mac()
        try:
            pasta = servidor_routes.criar_pasta_servidor()
            if not any(s["versao"] == versao for s in pasta.versoes_separadas(perfil_id)):
                raise SeparadaNaoEncontrada("Essa versão separada não está mais à espera de uma escolha.")
            if _ler_estado(perfil_id).get("pendente"):
                raise HTTPException(409, NAO_ENVIADO)
            pasta.pegar_trava(perfil_id, mac)
            try:
                _gravar_estado(perfil_id, versao=None)
                self._baixar_versao(pasta, perfil, versao, Andamento())
                nova = self._enviar(pasta, perfil_id, mac, (f"usou:{versao}",))
                _gravar_estado(perfil_id, versao=nova, pendente=False)
                pasta.escolher_separada(perfil_id, versao, "usada", mac)
            finally:
                pasta.soltar_trava(perfil_id, mac)
        except HTTPException:
            raise
        except Exception as erro:
            raise servidor_routes._traduzir(erro) from erro

    def _soltar_sem_enviar(self, perfil_id: str) -> None:
        mac = servidor_routes.nome_deste_mac()
        _gravar_estado(perfil_id, pendente=False)
        servidor_routes.criar_pasta_servidor().soltar_trava(perfil_id, mac)
