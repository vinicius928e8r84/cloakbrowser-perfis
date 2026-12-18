import asyncio
from threading import Event
from unittest.mock import Mock

import pytest

from backend import aquecimento_agenda as agenda
from backend import aquecimento_cronograma as cronograma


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


@pytest.mark.asyncio
async def test_encerrar_entre_leituras_do_mesmo_perfil(monkeypatch):
    iniciou, liberar, terminou = Event(), Event(), Event()
    pasta = Mock()

    def versoes(_):
        iniciou.set()
        assert liberar.wait(3)
        return [{'versao': 'teste'}]

    def consultar(perfil):
        try:
            return cronograma._no_servidor(perfil, True)
        finally:
            terminou.set()

    pasta.versoes_normais.side_effect = versoes
    monkeypatch.setattr(cronograma.servidor_routes, 'criar_pasta_servidor', lambda: pasta)
    monkeypatch.setattr(cronograma, '_do_servidor', {})
    monkeypatch.setattr(agenda.db, 'list_profiles', lambda: [{'id': 'teste'}])
    monkeypatch.setattr(agenda.browser_mgr, 'is_active', lambda _: False)
    monkeypatch.setattr(cronograma, 'motivo_para_nao_aquecer', consultar)
    tarefa = asyncio.create_task(agenda.conferir())
    try:
        assert await asyncio.to_thread(iniciou.wait, 2)
        tarefa.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarefa
    finally:
        liberar.set()
    assert await asyncio.to_thread(terminou.wait, 2)
    pasta.ler_arquivo.assert_not_called()
    pasta.ler_registro.assert_not_called()
    assert not cronograma._do_servidor
