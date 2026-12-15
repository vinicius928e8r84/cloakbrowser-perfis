import asyncio
import plistlib
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import browser_manager
from backend import dock_perfil as dock
from backend.runtime import RuntimeConfig


@pytest.fixture
def chromium(tmp_path, monkeypatch):
    pasta = tmp_path / "Chromium.app" / "Contents"
    binario = pasta / "MacOS" / "Chromium"
    binario.parent.mkdir(parents=True)
    binario.write_bytes(b"original")
    recursos = pasta / "Resources"
    recursos.mkdir()
    (recursos / "Assets.car").write_bytes(b"catalogo")
    (recursos / "app.icns").write_bytes(b"chromium")
    (pasta / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "Chromium", "CFBundleExecutable": "Chromium",
        "CFBundleIconName": "AppIcon", "CFBundleURLTypes": [{}],
    }))
    monkeypatch.setattr(dock, "sys", MagicMock(platform="darwin", frozen=False))
    monkeypatch.setattr(dock, "ensure_binary", lambda **_: str(binario))
    monkeypatch.setattr(dock, "subprocess", MagicMock(SubprocessError=dock.subprocess.SubprocessError))
    monkeypatch.setitem(sys.modules, "AppKit", MagicMock())
    return pasta


def test_icone_da_versao_empacotada(monkeypatch, tmp_path):
    app = tmp_path / "Clocap Browser.app" / "Contents"
    monkeypatch.setattr(dock, "sys", MagicMock(frozen=True, executable=str(app / "MacOS" / "Clocap")))
    assert dock._icone() == app / "Resources" / "perfil.icns"


async def test_perfis_independentes_com_a_mesma_logo(chromium):
    abrir = AsyncMock(side_effect=lambda **_: MagicMock())
    opcoes = {"license_key": None, "release_channel": "stable"}

    async def iniciar(identificador, nome):
        perfil = {"id": identificador, "name": nome}
        contexto = await dock.abrir_no_mac(abrir, perfil, opcoes)
        contexto.on.assert_not_called()
        return contexto.once.call_args.args[1]

    liberar = await asyncio.gather(iniciar("a", "São Paulo / 01"), iniciar("b", "Loja 02"))
    pastas = [Path(c.kwargs["executable_path"]).parents[1] for c in abrir.call_args_list]
    try:
        infos = [plistlib.loads((p / "Info.plist").read_bytes()) for p in pastas]
        assert {i["CFBundleDisplayName"] for i in infos} == {"São Paulo / 01", "Loja 02"}
        assert {p.parent.name for p in pastas} == {"São Paulo : 01.app", "Loja 02.app"}
        assert len({i["CFBundleIdentifier"] for i in infos}) == 2
        workspace = sys.modules["AppKit"].NSWorkspace.sharedWorkspace()
        for pasta, info in zip(pastas, infos, strict=True):
            workspace.setIcon_forFile_options_.assert_any_call(
                sys.modules["AppKit"].NSImage.alloc().initWithContentsOfFile_.return_value,
                str(pasta.parent), 0,
            )
            assert info["CFBundleName"] == info["CFBundleDisplayName"]
            assert "CFBundleURLTypes" not in info
            assert "CFBundleIconName" not in info
            assert not (pasta / "Resources" / "Assets.car").exists()
            assert (pasta / "Resources" / info["CFBundleIconFile"]).read_bytes() == dock._icone().read_bytes()
        assert (chromium / "Resources" / "app.icns").read_bytes() == b"chromium"
        assert plistlib.loads((chromium / "Info.plist").read_bytes())["CFBundleName"] == "Chromium"
    finally:
        await asyncio.gather(*(fechar() for fechar in liberar))
    assert all(not p.exists() for p in pastas)


async def test_falha_na_assinatura_preserva_abertura_normal(chromium):
    dock.subprocess.run.side_effect = [None, OSError("codesign")]
    abrir = AsyncMock()
    opcoes = {"license_key": None, "release_channel": "stable"}
    await dock.abrir_no_mac(abrir, {"id": "p", "name": "Loja"}, opcoes)
    abrir.assert_awaited_once_with(**opcoes)


async def test_se_navegador_falha_libera_pacote_e_repete_com_original(chromium, tmp_db, monkeypatch):
    manager = browser_manager.BrowserManager(RuntimeConfig("macos", "native", "native-window", tmp_db))
    manager._wait_for_cdp = AsyncMock()
    contexto = MagicMock(pages=[], close=AsyncMock())
    abrir = AsyncMock(side_effect=[RuntimeError("Falha ao abrir"), contexto])
    monkeypatch.setattr(browser_manager, "launch_persistent_context_async", abrir)
    perfil = {"id": "p", "name": "Loja", "user_data_dir": str(tmp_db / "p"), "capture_preview": False}
    await manager.launch(perfil)
    try:
        primeira, segunda = abrir.await_args_list
        assert not Path(primeira.kwargs["executable_path"]).exists()
        assert "executable_path" not in segunda.kwargs
        assert primeira.kwargs["user_data_dir"] == segunda.kwargs["user_data_dir"]
    finally:
        await manager.stop("p")


@pytest.mark.parametrize(("nome", "arquivo"), [
    ("[LOJA] - [13/12] - #10", "[LOJA] - [13:12] - #10.app"),
    ("  São Paulo\n#1\u202e  ", "São Paulo #1.app"),
    ("../../Teste", ":..:Teste.app"),
    ("...", "Perfil.app"),
    ("\x00", "Perfil.app"),
])
def test_nome_do_pacote_no_finder(nome, arquivo):
    assert dock._nome_pacote(nome) == arquivo


def test_limite_em_bytes_do_pacote():
    arquivo = dock._nome_pacote("🚀" * 150)
    assert arquivo.startswith("🚀") and arquivo.endswith(".app")
    assert len(arquivo.encode()) <= 255
