import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import browser_manager
from backend.browser_manager import BrowserManager
from backend.runtime import RuntimeConfig
from backend.tests.test_browser_manager import _launch_profile


@pytest.mark.asyncio
async def test_ultima_janela_no_mac_fecha_contexto_e_libera_perfil(tmp_db, monkeypatch):
    primeira, ultima = MagicMock(), MagicMock()
    contexto = MagicMock(pages=[primeira])
    contexto.close = AsyncMock()
    manager = BrowserManager(RuntimeConfig("macos", "native", "native-window", tmp_db))
    manager._wait_for_cdp = AsyncMock()
    manager.emprestimo.enviar_e_soltar = AsyncMock()
    monkeypatch.setattr(browser_manager, "launch_persistent_context_async", AsyncMock(return_value=contexto))

    perfil = {**_launch_profile(tmp_db), "capture_preview": False}
    aberto = await manager.launch(perfil)
    abriu_pagina = dict(chamada.args for chamada in contexto.on.call_args_list)["page"]
    contexto.pages.append(ultima)
    abriu_pagina(ultima)

    contexto.pages.remove(primeira)
    await primeira.on.call_args.args[1](primeira)
    contexto.close.assert_not_awaited()
    assert manager.is_active(aberto.profile_id)

    contexto.pages.remove(ultima)
    await ultima.on.call_args.args[1](ultima)
    contexto.close.assert_awaited_once()
    manager.emprestimo.enviar_e_soltar.assert_awaited_once_with(aberto.profile_id)
    assert aberto.cdp_port not in manager._cdp_ports
    assert not manager.is_active(aberto.profile_id)


@pytest.mark.asyncio
async def test_nova_pagina_durante_troca_de_janela_mantem_perfil():
    from backend import ultima_janela

    primeira = MagicMock()
    contexto = MagicMock(pages=[primeira])
    encerrar = AsyncMock()
    ultima_janela.acompanhar(contexto, encerrar)
    contexto.pages = []
    tarefa = asyncio.create_task(primeira.on.call_args.args[1](primeira))
    await asyncio.sleep(0)
    contexto.pages.append(MagicMock())
    await tarefa

    encerrar.assert_not_awaited()
