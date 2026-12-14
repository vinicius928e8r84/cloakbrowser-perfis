from __future__ import annotations

import asyncio
import json
import mimetypes
import os
import stat
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

from . import artifacts, pasta_anexos

PAINEL = """
ObjC.import('AppKit');
function run() {
    const app = $.NSApplication.sharedApplication;
    app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    const panel = $.NSOpenPanel.openPanel;
    panel.title = 'Anexar arquivos ou pastas';
    panel.prompt = 'Anexar';
    panel.canChooseFiles = true;
    panel.canChooseDirectories = true;
    panel.allowsMultipleSelection = true;
    app.activateIgnoringOtherApps(true);
    if (panel.runModal !== $.NSModalResponseOK) return '[]';
    const urls = panel.URLs;
    const paths = [];
    for (let i = 0; i < urls.count; i++) paths.push(ObjC.unwrap(urls.objectAtIndex(i).path));
    return JSON.stringify(paths);
}
"""

selecionando = asyncio.Lock()


def abrir() -> list[Path]:
    result = subprocess.run(
        ["/usr/bin/osascript", "-l", "JavaScript", "-e", PAINEL],
        capture_output=True, text=True, check=True, timeout=300,
    )
    return [Path(value) for value in json.loads(result.stdout)]


async def blocos(path: Path):
    with path.open("rb") as source:
        while data := await asyncio.to_thread(source.read, 1024 * 1024):
            yield data


def limite_multipart() -> str:
    return uuid4().hex


async def resposta_rascunho(paths: list[Path], boundary: str):
    manifest = {"items": [], "errors": []}
    remaining = artifacts.MAX_PROFILE_ARTIFACT_BYTES
    for index, path in enumerate(paths):
        name = artifacts.safe_filename(path.name or "Pasta")
        temp = None
        try:
            folder = path.is_dir()
            if folder:
                temp, source = await asyncio.to_thread(
                    pasta_anexos.zip_da_pasta, path, name, min(artifacts.MAX_ARTIFACT_BYTES, remaining)
                )
            else:
                source = path
            info = source.stat()
            if not stat.S_ISREG(info.st_mode):
                raise OSError("Unsupported attachment")
            if info.st_size > min(artifacts.MAX_ARTIFACT_BYTES, remaining):
                raise artifacts.ArtifactTooLarge("O item excede o limite de anexos.")
        except (OSError, artifacts.ArtifactTooLarge) as exc:
            if temp is not None:
                temp.cleanup()
            detail = str(exc) if isinstance(exc, artifacts.ArtifactTooLarge) else "Não foi possível ler o item."
            manifest["errors"].append(f"{name}: {detail}")
            continue
        remaining -= info.st_size
        field = f"item-{index}"
        content_type = "application/zip" if folder else mimetypes.guess_type(name)[0] or "application/octet-stream"
        try:
            yield (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="attachment"\r\n'
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode("ascii")
            async for data in blocos(source):
                yield data
            yield b"\r\n"
        finally:
            if temp is not None:
                temp.cleanup()
        manifest["items"].append({"field": field, "name": f"{name}.zip" if folder else name, "folder": folder})
    yield f'--{boundary}\r\nContent-Disposition: form-data; name="manifest"\r\n\r\n'.encode("ascii")
    yield json.dumps(manifest).encode("ascii")
    yield f"\r\n--{boundary}--\r\n".encode("ascii")


def copiar_pasta(folder: Path, target: Path) -> int:
    total = 0

    def falha(error: OSError) -> None:
        raise error

    for current, dirs, files in os.walk(folder, onerror=falha):
        parent = Path(current)
        dirs[:] = [name for name in dirs if not (parent / name).is_symlink()]
        dest = target / parent.relative_to(folder)
        dest.mkdir(parents=True, exist_ok=True)
        for name in files:
            path = parent / name
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                continue
            total += info.st_size
            if total > artifacts.MAX_ARTIFACT_BYTES:
                raise artifacts.ArtifactTooLarge("A pasta excede o limite de tamanho por anexo.")
            shutil.copyfile(path, dest / name)
    return total
