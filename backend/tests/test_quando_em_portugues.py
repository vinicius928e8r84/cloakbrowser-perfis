from __future__ import annotations

from datetime import datetime, timedelta

from backend import quando_em_portugues as q

AGORA = datetime(2026, 12, 1, 12, 0).astimezone()


def local(dia: int, hora: int, minuto: int, mes: int = 12) -> datetime:
    return datetime(2026, mes, dia, hora, minuto).astimezone()


def test_hora_sem_zero_na_frente():
    assert q.hora(local(1, 9, 10)) == "9:10"
    assert q.hora(local(1, 21, 5)) == "21:05"


def test_dia_hoje_ontem_ou_data():
    assert q.dia(local(1, 9, 10), AGORA) == "hoje"
    assert q.dia(local(30, 21, 40, mes=11), AGORA) == "ontem"
    assert q.dia(local(26, 14, 10, mes=11), AGORA) == "26/11"


def test_lido_com_nanossegundos_e_com_z():
    assert q.ler_instante("2026-12-01T12:00:00.123456789-03:00") == datetime.fromisoformat("2026-12-01T12:00:00.123456-03:00")
    assert q.ler_instante("2026-12-01T12:00:00Z") == datetime.fromisoformat("2026-12-01T12:00:00+00:00")
    assert q.ler_instante("") is None
    assert q.ler_instante("lixo") is None


def test_ha_quanto_tempo():
    assert q.ha(AGORA - timedelta(seconds=20), AGORA) == "há instantes"
    assert q.ha(AGORA - timedelta(minutes=5), AGORA) == "há 5 min"
    assert q.ha(AGORA - timedelta(hours=2, minutes=20), AGORA) == "há 2 h"
    assert q.ha(AGORA - timedelta(days=1, hours=3), AGORA) == "há 1 dia"
    assert q.ha(AGORA - timedelta(days=3), AGORA) == "há 3 dias"
