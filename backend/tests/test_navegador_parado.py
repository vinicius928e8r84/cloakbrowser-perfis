import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import browser_manager as module
from backend.browser_manager import BrowserManager
from backend.runtime import RuntimeConfig

RUNTIME = RuntimeConfig(
    host_os="darwin",
    runtime_mode="native",
    viewer_mode="native-window",
    data_dir=Path("/tmp/manager-data"),
)


def _perfil(tmp_path: Path) -> dict:
    return {
        "id": "p1",
        "name": "Loja",
        "fingerprint_seed": 12345,
        "user_data_dir": str(tmp_path / "perfil"),
        "launch_args": [],
    }


async def _abrir(monkeypatch, tmp_path: Path, perfil_extra: dict | None = None):
    visto: dict = {}

    async def abrir_navegador(**opcoes):
        visto["env_no_momento"] = os.environ.get("CLOAKBROWSER_AUTO_UPDATE")
        visto["opcoes"] = opcoes
        contexto = MagicMock(pages=[])
        contexto.add_init_script = AsyncMock()
        return contexto

    monkeypatch.setattr(module, "launch_persistent_context_async", abrir_navegador)
    manager = BrowserManager(RUNTIME)
    manager._wait_for_cdp = AsyncMock()
    perfil = {**_perfil(tmp_path), **(perfil_extra or {})}
    rodando = await manager.launch(perfil)
    tarefas = [t for t in (rodando.download_task, rodando.screenshot_task) if t is not None]
    for tarefa in tarefas:
        tarefa.cancel()
    return visto


@pytest.mark.asyncio
@pytest.mark.parametrize("antes", [None, "true", "TRUE", "false"])
async def test_perfil_abre_com_atualizacao_desligada(monkeypatch, tmp_path: Path, antes):
    if antes is None:
        monkeypatch.delenv("CLOAKBROWSER_AUTO_UPDATE", raising=False)
    else:
        monkeypatch.setenv("CLOAKBROWSER_AUTO_UPDATE", antes)

    visto = await _abrir(monkeypatch, tmp_path)

    assert visto["env_no_momento"] == "false"


@pytest.mark.asyncio
async def test_perfil_abre_com_a_chave_fixa_pedida_pelo_manager(monkeypatch, tmp_path: Path):
    visto = await _abrir(monkeypatch, tmp_path, {"launch_args": ["--lang=pt-BR"]})

    args = visto["opcoes"]["args"]
    assert "--use-mock-keychain" in args
    assert "--lang=pt-BR" in args


@pytest.mark.asyncio
async def test_perfil_abre_sempre_no_canal_estavel(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("CLOAKBROWSER_RELEASE_CHANNEL", "preview")

    visto = await _abrir(monkeypatch, tmp_path)

    assert visto["opcoes"]["release_channel"] == "stable"
