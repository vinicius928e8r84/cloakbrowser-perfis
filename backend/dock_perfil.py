from __future__ import annotations

import asyncio
import hashlib
import logging
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from cloakbrowser.download import ensure_binary

from .runtime import bundle_dir

logger = logging.getLogger("cloakbrowser.manager.dock")


def _icone() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parents[1] / "Resources" / "perfil.icns"
    return bundle_dir() / "packaging" / "perfil.icns"


def _aplicar_icone_transparente(app: Path) -> None:
    try:
        from AppKit import NSImage, NSWorkspace
    except ImportError:
        return
    try:
        imagem = NSImage.alloc().initWithContentsOfFile_(str(app / "Contents/Resources/app.icns"))
        if imagem is not None:
            NSWorkspace.sharedWorkspace().setIcon_forFile_options_(imagem, str(app), 0)
    except Exception as erro:
        logger.warning("O macOS não aplicou a transparência do ícone: %s", erro)


def _nome_pacote(nome: str) -> str:
    limpo = "".join(c for c in " ".join(nome.split()) if unicodedata.category(c) not in {"Cc", "Cf"})
    texto = limpo.strip(" .").replace(":", "∶").replace("/", ":")
    base = texto.encode("utf-8")[:251].decode("utf-8", "ignore").rstrip(" .")
    return (base or "Perfil") + ".app"


def _montar(binario: Path, pasta: Path, perfil_id: str, nome: str) -> Path:
    origem = binario.parents[1]
    destino = pasta / _nome_pacote(nome) / "Contents"
    info = plistlib.loads((origem / "Info.plist").read_bytes())
    for chave in (
        "CFBundleIconName", "CFBundleURLTypes", "CFBundleDocumentTypes",
        "UTExportedTypeDeclarations", "UTImportedTypeDeclarations",
        "ASWebAuthenticationSessionWebBrowserSupportCapabilities", "NSUserActivityTypes",
    ):
        info.pop(chave, None)
    identificador = hashlib.sha256(perfil_id.encode()).hexdigest()[:32]
    info.update(
        CFBundleName=nome,
        CFBundleDisplayName=nome,
        CFBundleIdentifier=f"dev.clocap.perfil.{identificador}",
        CFBundleIconFile="app.icns",
    )
    executavel = destino / "MacOS" / binario.name
    executavel.parent.mkdir(parents=True)
    shutil.copy2(binario, executavel)
    subprocess.run(
        ["/bin/cp", "-cR", origem / "Frameworks", destino / "Frameworks"],
        check=True, capture_output=True, timeout=30,
    )
    shutil.copytree(
        origem / "Resources", destino / "Resources",
        ignore=shutil.ignore_patterns("Assets.car", "app.icns"),
    )
    shutil.copyfile(_icone(), destino / "Resources" / "app.icns")
    (destino / "Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(
        ["/usr/bin/codesign", "--force", "--sign", "-", destino.parent],
        check=True, capture_output=True, timeout=15,
    )
    _aplicar_icone_transparente(destino.parent)
    return executavel


def _preparar(perfil, opcoes):
    binario = Path(ensure_binary(
        license_key=opcoes["license_key"], release_channel=opcoes["release_channel"],
    ))
    if binario.parent.name != "MacOS" or binario.parent.parent.name != "Contents":
        return None
    pasta = tempfile.TemporaryDirectory(prefix="clocap-", ignore_cleanup_errors=True)
    try:
        caminho = _montar(binario, Path(pasta.name), perfil["id"], perfil["name"])
        return pasta, str(caminho)
    except BaseException:
        pasta.cleanup()
        raise


async def abrir_no_mac(abrir, perfil, opcoes):
    if sys.platform != "darwin" or not perfil.get("name"):
        return await abrir(**opcoes)
    try:
        preparado = await asyncio.to_thread(_preparar, perfil, opcoes)
    except (OSError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError) as erro:
        logger.warning("Não foi possível personalizar o Dock: %s", erro)
        preparado = None
    if not preparado:
        return await abrir(**opcoes)

    pasta, executavel = preparado
    try:
        contexto = await abrir(**opcoes, executable_path=executavel)
    except BaseException:
        await asyncio.to_thread(pasta.cleanup)
        raise

    async def liberar(*_):
        await asyncio.to_thread(pasta.cleanup)

    contexto.once("close", liberar)
    return contexto
