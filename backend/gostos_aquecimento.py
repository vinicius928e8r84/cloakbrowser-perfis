from __future__ import annotations

import logging
import unicodedata
from dataclasses import dataclass, field

from . import gostos_entrada, gostos_ia, gostos_perfil, modelos_da_ia
from .listas_registro import TIPOS

logger = logging.getLogger("cloakbrowser.manager.gostos")

SEM_CHAVE = "sem chave da IA em Configurações"
NAO_GUARDOU = "não consegui guardar os gostos no perfil"
CIDADE_DIFERENTE = "a cidade da pessoa não é a da saída do proxy"


@dataclass
class Preparo:
    gostos: tuple[str, ...] = ()
    saida: dict = field(default_factory=dict)
    motivo_sem_gostos: str | None = None
    sem_cidade: bool = False

    def notas(self) -> dict:
        return {"gostos_nao_descobertos": self.motivo_sem_gostos, "sem_busca_com_cidade": self.sem_cidade}


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


def mesma_cidade(a: str, b: str) -> bool:
    return _sem_acento(a) == _sem_acento(b)


def _descobrir(perfil: dict) -> tuple[dict | None, str | None]:
    modelo = modelos_da_ia.modelo_do_agente() or modelos_da_ia.PADRAO
    provedor, modelo = modelos_da_ia.destino(modelo)
    chave = modelos_da_ia.chave_do_provedor(provedor)
    if chave is None:
        return None, SEM_CHAVE
    try:
        achados = gostos_ia.descobrir(chave, gostos_entrada.montar(perfil), TIPOS, modelo=modelo, provedor=provedor)
    except gostos_ia.ErroDaIA as erro:
        return None, erro.motivo
    try:
        gostos_perfil.gravar(perfil["id"], achados["gostos"], achados["cidade"])
    except OSError:
        return None, NAO_GUARDOU
    return achados, None


def preparar(perfil: dict, saida: dict) -> Preparo:
    conhecidos = gostos_perfil.ler(perfil["id"])
    motivo = None
    if conhecidos is None:
        conhecidos, motivo = _descobrir(perfil)
        if motivo:
            logger.info("Gostos do perfil %s não descobertos: %s", perfil["id"], motivo)
    if conhecidos is None:
        return Preparo(saida=saida, motivo_sem_gostos=motivo)
    preparo = Preparo(gostos=tuple(conhecidos["gostos"]), saida=saida)
    da_pessoa, da_saida = conhecidos["cidade"], (saida.get("city") or "").strip()
    if da_pessoa and da_saida and not mesma_cidade(da_pessoa, da_saida):
        preparo.saida = {**saida, "city": ""}
        preparo.sem_cidade = True
    return preparo
