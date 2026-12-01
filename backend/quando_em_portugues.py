from __future__ import annotations

import re
from datetime import datetime, timezone

FRACAO_LONGA = re.compile(r"(\.\d{6})\d+")


def ler_instante(texto: str | None) -> datetime | None:
    if not texto:
        return None
    ajustado = FRACAO_LONGA.sub(r"\1", texto.strip())
    if ajustado.endswith("Z"):
        ajustado = ajustado[:-1] + "+00:00"
    try:
        instante = datetime.fromisoformat(ajustado)
    except ValueError:
        return None
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return instante.astimezone()


def hora(instante: datetime) -> str:
    return f"{instante.hour}:{instante.minute:02d}"


def dia(instante: datetime, agora: datetime) -> str:
    diferenca = (agora.date() - instante.date()).days
    if diferenca == 0:
        return "hoje"
    if diferenca == 1:
        return "ontem"
    return f"{instante.day:02d}/{instante.month:02d}"


def ha(instante: datetime, agora: datetime) -> str:
    segundos = max(0, int((agora - instante).total_seconds()))
    if segundos < 60:
        return "há instantes"
    if segundos < 3600:
        return f"há {segundos // 60} min"
    if segundos < 86400:
        return f"há {segundos // 3600} h"
    dias = segundos // 86400
    return f"há {dias} dia" if dias == 1 else f"há {dias} dias"
