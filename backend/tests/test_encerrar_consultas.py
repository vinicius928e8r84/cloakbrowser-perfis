import asyncio
from threading import Event
from unittest.mock import Mock

import pytest

from backend import aquecimento_agenda as agenda


@pytest.mark.asyncio
async def test_encerrar_nao_inicia_leituras_dos_perfis_restantes(monkeypatch):
    iniciou, liberar, terminou = Event(), Event(), Event()
    consultados = []

    def consultar(perfil):
        consultados.append(perfil)
        iniciou.set()
        assert liberar.wait(3)
        return None

    def perfis():
        try:
            yield from ({'id': str(i)} for i in range(10))
        finally:
            terminou.set()

    monkeypatch.setattr(agenda.db, 'list_profiles', perfis)
    monkeypatch.setattr(agenda.browser_mgr, 'is_active', lambda _: False)
    monkeypatch.setattr(agenda.aquecimento_cronograma, 'motivo_para_nao_aquecer', consultar)
    iniciar = Mock()
    monkeypatch.setattr(agenda.lote, 'iniciar', iniciar)
    tarefa = asyncio.create_task(agenda.conferir())
    try:
        assert await asyncio.to_thread(iniciou.wait, 2)
        tarefa.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarefa
    finally:
        liberar.set()
    assert await asyncio.to_thread(terminou.wait, 2)
    assert consultados == ['0']
    iniciar.assert_not_called()
