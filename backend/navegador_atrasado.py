from __future__ import annotations

from datetime import UTC, datetime

from . import versao_combinada
from .settings_store import load_settings, save_settings

CHAVE = "navegador_atrasado_desde"
DIAS_PARA_AVISAR = 30


def _desde(guardado: dict, combinada: str, agora: datetime) -> datetime:
    visto = guardado.get(CHAVE)
    if isinstance(visto, dict) and visto.get("combinada") == combinada:
        try:
            return datetime.fromisoformat(str(visto.get("desde")))
        except ValueError:
            pass
    guardado[CHAVE] = {"combinada": combinada, "desde": agora.isoformat(timespec="seconds")}
    save_settings(guardado)
    return agora


def atraso(combinada: str | None, ultimo: str | None, local: str | None, agora: datetime | None = None) -> dict | None:
    agora = agora or datetime.now(UTC)
    guardado = load_settings()
    if not combinada or not versao_combinada.navegador_mais_novo(ultimo, combinada):
        if CHAVE in guardado:
            guardado.pop(CHAVE)
            save_settings(guardado)
        return None
    dias = max((agora - _desde(guardado, combinada, agora)).days, 0)
    return {
        "combinada": combinada,
        "ultimo": ultimo,
        "dias": dias,
        "aviso": dias >= DIAS_PARA_AVISAR,
        "este_mac_tem_o_novo": bool(local) and not versao_combinada.navegador_mais_novo(ultimo, local),
    }
