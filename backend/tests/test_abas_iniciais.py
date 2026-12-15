from unittest.mock import AsyncMock, MagicMock

import pytest
from cloakbrowser.config import IGNORE_DEFAULT_ARGS

from backend import browser_manager
from backend.runtime import RuntimeConfig


@pytest.mark.asyncio
@pytest.mark.parametrize("restaurar", [True, False])
async def test_abertura_sem_aba_em_branco(tmp_db, monkeypatch, restaurar):
    runtime = RuntimeConfig("macos", "native", "native-window", tmp_db)
    manager = browser_manager.BrowserManager(runtime)
    manager._wait_for_cdp = AsyncMock()
    abrir = AsyncMock(return_value=MagicMock(pages=[]))
    monkeypatch.setattr(browser_manager, "launch_persistent_context_async", abrir)
    perfil = {
        "id": "teste",
        "name": "Teste",
        "user_data_dir": str(tmp_db / "perfil"),
        "capture_preview": False,
    }
    if not restaurar:
        perfil["restore_session"] = False

    padrao = list(IGNORE_DEFAULT_ARGS)
    await manager.launch(perfil)

    opcoes = abrir.await_args.kwargs
    assert opcoes["ignore_default_args"] == [*padrao, "about:blank"]
    assert IGNORE_DEFAULT_ARGS == padrao
    assert ("--restore-last-session" in opcoes["args"]) == restaurar
