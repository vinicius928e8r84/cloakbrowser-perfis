from __future__ import annotations

import asyncio
import json
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import HTTPException

from . import artifacts, servidor_config, servidor_routes, versao_combinada
from . import database as db
from .pasta_servidor import TravaOcupada
from .servidor_restic import Cancelado
from .servidor_transporte import ErroDeTransporte
from .settings_store import load_settings

logger = logging.getLogger("cloakbrowser.manager.emprestimo")

CANCELADO = "Abertura cancelada. A trava do perfil foi solta."
ENVIANDO_AGORA = "O Manager está enviando este perfil agora. Tente abrir de novo em instantes."
NAO_ENVIOU = "Não consegui enviar agora. O Manager tenta de novo sozinho em alguns minutos."
INTERVALO_DO_REENVIO = 180
SEM_SERVIDOR = (
    "Não consegui falar com o servidor, então o perfil não foi aberto. "
    "Confira se a rede privada está ligada e tente de novo."
)


class EmUsoPorOutroMac(HTTPException):
    def __init__(self, detalhe: str, mac: str):
        super().__init__(409, detalhe)
        self.mac = mac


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
    arquivo.write_text(json.dumps({**_ler_estado(perfil_id), **campos}), encoding="utf-8")


def _caminho_do_resumo(perfil_id: str) -> str:
    return f"servidor/envio/{perfil_id}/perfil.json"


def _resumo(perfil_id: str) -> dict:
    perfil = db.get_profile(perfil_id) or {}
    perfil.pop("user_data_dir", None)
    anexos = [a for a in db.list_artifacts(perfil_id) if a["state"] == "ready"]
    return {"perfil": perfil, "anexos": anexos}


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
        self._minhas: set[str] = set()
        self._nao_enviados: set[str] = set()
        self._abrindo: set[str] = set()
        self._reenviando: set[str] = set()
        self._guarda = threading.Lock()
        self.avisos: list[str] = []
        self.encerrando: dict | None = None

    @staticmethod
    def ligado() -> bool:
        return versao_combinada.ligado(load_settings())

    def andamento(self, perfil_id: str) -> dict | None:
        atual = self._andamentos.get(perfil_id)
        if atual is None:
            return None
        return {"etapa": atual.etapa, "baixado": atual.baixado, "total": atual.total}

    def cancelar(self, perfil_id: str) -> bool:
        atual = self._andamentos.get(perfil_id)
        if atual is None or atual.etapa == "abrindo":
            return False
        atual.cancelar.set()
        return True

    async def pegar_e_baixar(self, perfil: dict) -> None:
        if not self.ligado():
            return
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

    async def enviar_e_soltar(self, perfil_id: str) -> None:
        self._andamentos.pop(perfil_id, None)
        if perfil_id not in self._minhas:
            return
        try:
            await asyncio.to_thread(self._enviar_e_soltar, perfil_id)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Perfil %s: não consegui enviar ao fechar, a trava fica: %s", perfil_id, erro)
        self._minhas.discard(perfil_id)
        self._nao_enviados.discard(perfil_id)

    def pendentes(self) -> list[str]:
        pasta = _arquivo_de_estado("x").parent
        if not self.ligado() or not pasta.is_dir():
            return []
        with self._guarda:
            ocupados = self._minhas | self._abrindo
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
            if perfil_id in self._minhas | self._abrindo | self._reenviando:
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

    async def repetir_reenvio(self, intervalo: float = INTERVALO_DO_REENVIO) -> None:
        while True:
            await asyncio.sleep(intervalo)
            if self.encerrando is None:
                try:
                    await self.varrer()
                except Exception as erro:  # noqa: BLE001
                    logger.warning("Não consegui conferir os envios pendentes: %s", erro)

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
            pendente = bool(_ler_estado(perfil_id).get("pendente"))
            try:
                pasta.pegar_trava(perfil_id, mac)
            except TravaOcupada as ocupada:
                if ocupada.trava.mac != mac:
                    raise
            except ErroDeTransporte:
                if not pendente:
                    raise
            pegou = True
            self._minhas.add(perfil_id)
            self._conferir_cancelamento(atual)
            if pendente:
                self._nao_enviados.add(perfil_id)
            else:
                self._baixar_o_que_mudou(pasta, perfil, atual)
            _gravar_estado(perfil_id, pendente=True, so_soltar=False)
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
            raise EmUsoPorOutroMac(servidor_routes._traduzir(ocupada).detail, ocupada.trava.mac) from ocupada
        except Exception as erro:
            self._largar(perfil_id, pegou)
            raise servidor_routes._traduzir(erro) from erro

    def _largar(self, perfil_id: str, pegou: bool) -> None:
        if not pegou:
            return
        if perfil_id in self._nao_enviados:
            self._nao_enviados.discard(perfil_id)
            self._minhas.discard(perfil_id)
            return
        try:
            self._soltar_sem_enviar(perfil_id)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Perfil %s: não consegui soltar a trava: %s", perfil_id, erro)
        self._minhas.discard(perfil_id)

    @staticmethod
    def _conferir_cancelamento(atual: Andamento) -> None:
        if atual.cancelar.is_set():
            raise Cancelado(CANCELADO)

    def _baixar_o_que_mudou(self, pasta, perfil: dict, atual: Andamento) -> None:
        perfil_id = perfil["id"]
        versoes = pasta.versoes(perfil_id)
        if not versoes:
            return
        mais_nova = versoes[-1]["versao"]
        if _ler_estado(perfil_id).get("versao") == mais_nova:
            return
        atual.etapa = "baixando"
        somado = [0, 0]
        ultimo = [0, 0]

        def progresso(baixado: int, total: int) -> None:
            ultimo[:] = [baixado, total]
            atual.baixado = somado[0] + baixado
            atual.total = somado[1] + total

        partes = [
            (f"profiles/{perfil_id}", Path(db.user_data_dir_for(perfil_id)), True),
            (f"artifacts/{perfil_id}", artifacts.artifact_dir(perfil_id), False),
        ]
        for subpasta, destino, apagar in partes:
            ultimo[:] = [0, 0]
            pasta.baixar_parte(
                perfil_id, mais_nova, subpasta, destino, apagar, progresso, atual.cancelar.is_set
            )
            somado[0] += ultimo[0]
            somado[1] += ultimo[1]
        dados = pasta.ler_arquivo(perfil_id, mais_nova, "/" + _caminho_do_resumo(perfil_id))
        _aplicar_resumo(perfil_id, json.loads(dados))
        perfil.update(db.get_profile(perfil_id) or {})
        _gravar_estado(perfil_id, versao=mais_nova)

    def _enviar_e_soltar(self, perfil_id: str) -> None:
        mac = servidor_routes.nome_deste_mac()
        pasta = servidor_routes.criar_pasta_servidor()
        if not _ler_estado(perfil_id).get("so_soltar"):
            raiz = Path(db.DATA_DIR)
            arquivo = raiz / _caminho_do_resumo(perfil_id)
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(json.dumps(_resumo(perfil_id)), encoding="utf-8")
            Path(db.user_data_dir_for(perfil_id)).mkdir(parents=True, exist_ok=True)
            artifacts.artifact_dir(perfil_id).mkdir(parents=True, exist_ok=True)
            caminhos = [f"profiles/{perfil_id}", f"artifacts/{perfil_id}", _caminho_do_resumo(perfil_id)]
            versao = pasta.enviar_dados(perfil_id, raiz, caminhos, mac)
            _gravar_estado(perfil_id, versao=versao, so_soltar=True)
        pasta.soltar_trava(perfil_id, mac)
        _gravar_estado(perfil_id, pendente=False, so_soltar=False)

    def _soltar_sem_enviar(self, perfil_id: str) -> None:
        mac = servidor_routes.nome_deste_mac()
        _gravar_estado(perfil_id, pendente=False)
        servidor_routes.criar_pasta_servidor().soltar_trava(perfil_id, mac)
