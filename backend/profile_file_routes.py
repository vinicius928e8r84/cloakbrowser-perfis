from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from . import artifacts
from . import database as db
from . import pasta_anexos, relatorios_perfil

from .browser_instance import browser_mgr
from .models import (
    ArtifactResponse,
)

from . import profile_file_upload
from .profile_file_helpers import _artifact_response, _attachment_folder, _require_profile

router = APIRouter()
router.include_router(profile_file_upload.router)

_IMAGE_PREVIEWS = {
    ".avif": "image/avif", ".gif": "image/gif", ".jpeg": "image/jpeg", ".jpg": "image/jpeg",
    ".png": "image/png", ".webp": "image/webp", ".bmp": "image/bmp",
}
_TEXT_PREVIEWS = {".txt", ".csv", ".tsv", ".md", ".log", ".json", ".xml", ".html", ".htm"}


def _file_for_preview(profile_id: str, artifact_id: str, path: str | None) -> Path:
    if path is None:
        _require_profile(profile_id)
        row = db.get_artifact(profile_id, artifact_id)
        if row and row["kind"] != "folder" and row["state"] == "ready":
            item = artifacts.artifact_path(profile_id, artifact_id, row["name"])
            if not item.is_symlink() and item.is_file():
                return item
    else:
        root = _attachment_folder(profile_id, artifact_id)
        try:
            item = pasta_anexos.dentro_da_pasta(root, path)
            if item.is_file():
                return item
        except FileNotFoundError:
            pass
    raise HTTPException(status_code=404, detail="Arquivo não encontrado.")


@router.post("/api/profiles/{profile_id}/files/{artifact_id}/open")
def open_profile_file(profile_id: str, artifact_id: str, request: Request, path: str | None = None):
    origin = f"{request.url.scheme}://{request.url.netloc}"
    if (sys.platform != "darwin" or getattr(sys, "frozen", False)
            or not relatorios_perfil.acesso_local(request) or request.headers.get("origin") != origin):
        return {"opened": False}
    item = _file_for_preview(profile_id, artifact_id, path)
    extension = item.suffix.lower()
    if extension in _IMAGE_PREVIEWS or extension in {".pdf", ".tif", ".tiff", ".heic"}:
        app = "/System/Applications/Preview.app"
    elif extension in {".txt", ".rtf", ".csv", ".tsv", ".md", ".log"}:
        app = "/System/Applications/TextEdit.app"
    else:
        return {"opened": False}
    try:
        subprocess.run(["/usr/bin/open", "-a", app, str(item.absolute())], check=True, timeout=5, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        return {"opened": False}
    return {"opened": True}


@router.get("/api/profiles/{profile_id}/files/{artifact_id}/preview")
def preview_profile_file(profile_id: str, artifact_id: str, path: str | None = None):
    item = _file_for_preview(profile_id, artifact_id, path)
    extension = item.suffix.lower()
    media_type = _IMAGE_PREVIEWS.get(extension)
    if extension == ".pdf":
        media_type = "application/pdf"
    if extension in _TEXT_PREVIEWS:
        media_type = "text/plain"
    if media_type is None:
        raise HTTPException(status_code=415, detail="Este formato não tem prévia no painel.")
    return FileResponse(
        item, media_type=media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.get("/api/profiles/{profile_id}/files", response_model=list[ArtifactResponse])
def list_profile_files(profile_id: str, include_default_folders: bool = False):
    _require_profile(profile_id)
    rows = pasta_anexos.listar_com_pastas_padrao(profile_id) if include_default_folders else db.list_artifacts(profile_id)
    return [_artifact_response(row) for row in rows]


class ArtifactRename(BaseModel):
    name: str


@router.get("/api/profiles/{profile_id}/files/{artifact_id}/contents")
def list_attachment_folder(profile_id: str, artifact_id: str, request: Request, path: str = ""):
    root = _attachment_folder(profile_id, artifact_id)
    try:
        folder = pasta_anexos.dentro_da_pasta(root, path)
        entries = [
            {"name": entry.name, "path": entry.relative_to(root).as_posix(), "directory": entry.is_dir()}
            for entry in sorted(folder.iterdir(), key=lambda item: (not item.is_dir(), item.name.casefold()))
            if not entry.is_symlink() and (entry.is_dir() or entry.is_file())
        ]
        if not path and relatorios_perfil.acesso_local(request):
            category = pasta_anexos.categoria_da_pasta(profile_id, artifact_id)
            if category:
                filename = relatorios_perfil.nome_arquivo(category)
                entries.insert(0, {"name": filename, "path": filename, "directory": False, "report": True})
        return entries
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise HTTPException(status_code=404, detail="Pasta não encontrada.") from exc


@router.get("/api/profiles/{profile_id}/files/{artifact_id}/report")
def download_profile_report(profile_id: str, artifact_id: str, request: Request):
    if not relatorios_perfil.acesso_local(request):
        raise HTTPException(status_code=403, detail="Abra o painel local para baixar este arquivo.")
    profile = _require_profile(profile_id)
    category = pasta_anexos.categoria_da_pasta(profile_id, artifact_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado.")
    return relatorios_perfil.baixar(category, profile, request)


@router.get("/api/profiles/{profile_id}/files/{artifact_id}/entry")
def download_attachment_entry(profile_id: str, artifact_id: str, path: str):
    root = _attachment_folder(profile_id, artifact_id)
    try:
        file = pasta_anexos.dentro_da_pasta(root, path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.") from exc
    if file.is_dir() and file != root:
        temp, output = pasta_anexos.zip_da_pasta(file, file.name)
        return FileResponse(
            output, filename=f"{file.name}.zip", media_type="application/zip",
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
            background=BackgroundTask(temp.cleanup),
        )
    if not file.is_file():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return FileResponse(
        file, filename=file.name, media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


def _attachment_entry_for_edit(profile_id: str, artifact_id: str, path: str) -> tuple[Path, Path]:
    _require_profile(profile_id, writable=True)
    root = _attachment_folder(profile_id, artifact_id)
    try:
        entry = pasta_anexos.dentro_da_pasta(root, path)
        if entry != root and (entry.is_file() or entry.is_dir()):
            return root, entry
    except FileNotFoundError:
        pass
    raise HTTPException(status_code=404, detail="Item não encontrado.")


@router.patch("/api/profiles/{profile_id}/files/{artifact_id}/entry")
async def rename_attachment_entry(profile_id: str, artifact_id: str, path: str, body: ArtifactRename):
    root, entry = _attachment_entry_for_edit(profile_id, artifact_id, path)
    raw_name = body.name.strip()
    if raw_name in ("", ".", "..") or any(char in raw_name for char in ("/", "\\", "\x00")):
        raise HTTPException(status_code=422, detail="Digite um nome válido.")
    target = entry.with_name(artifacts.safe_filename(raw_name))
    if target.is_symlink() or (target.exists() and (
        target.name.casefold() != entry.name.casefold() or not target.samefile(entry)
    )):
        raise HTTPException(status_code=409, detail="Já existe um item com esse nome nesta pasta.")
    try:
        if entry != target:
            entry.rename(target)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Não foi possível renomear o item.") from exc
    return {"name": target.name, "path": target.relative_to(root).as_posix(), "directory": target.is_dir()}


@router.delete("/api/profiles/{profile_id}/files/{artifact_id}/entry")
async def trash_attachment_entry(profile_id: str, artifact_id: str, path: str):
    _, entry = _attachment_entry_for_edit(profile_id, artifact_id, path)
    trash = Path.home() / ".Trash" if sys.platform == "darwin" else Path(db.DATA_DIR) / "trash"
    destination = trash / f"Clocap-{db.new_artifact_id()}"
    try:
        trash.mkdir(mode=0o700, exist_ok=True)
        destination.mkdir(mode=0o700)
        shutil.move(entry, destination / entry.name)
    except OSError as exc:
        if destination.is_dir() and not any(destination.iterdir()):
            destination.rmdir()
        raise HTTPException(status_code=500, detail="Não foi possível mover o item para a Lixeira.") from exc
    return {"ok": True}


@router.get("/api/profiles/{profile_id}/files/{artifact_id}")
def download_profile_file(profile_id: str, artifact_id: str):
    _require_profile(profile_id)
    row = db.get_artifact(profile_id, artifact_id)
    if not row:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if row["state"] == "pending":
        raise HTTPException(status_code=409, detail="Download is still in progress")
    path = artifacts.artifact_path(profile_id, artifact_id, row["name"])
    materializada = pasta_anexos.pasta_materializada(path) if row["kind"] == "folder" else None
    if materializada is not None:
        name = row["name"] if path.is_dir() else (row["name"][:-4] if row["name"].lower().endswith(".zip") else row["name"])
        temp, output = pasta_anexos.zip_da_pasta(materializada, name or "Pasta")
        return FileResponse(
            output, filename=f'{name or "Pasta"}.zip', media_type="application/zip",
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
            background=BackgroundTask(temp.cleanup),
        )
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact bytes are missing")
    return FileResponse(
        path,
        filename=row["name"],
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.get("/api/profiles/{profile_id}/file-folder")
def get_profile_file_folder(profile_id: str):
    profile = _require_profile(profile_id)
    return {"name": pasta_anexos.nome(profile_id, profile["name"])}


@router.patch("/api/profiles/{profile_id}/file-folder")
def rename_profile_file_folder(profile_id: str, body: ArtifactRename):
    _require_profile(profile_id, writable=True)
    name = body.name.strip()
    if name in ("", ".", "..") or "/" in name or "\\" in name:
        raise HTTPException(status_code=422, detail="Digite um nome de pasta válido.")
    return {"name": pasta_anexos.renomear(profile_id, name)}


@router.get("/api/profiles/{profile_id}/file-folder/download")
def download_profile_file_folder(profile_id: str):
    profile = _require_profile(profile_id)
    name = pasta_anexos.nome(profile_id, profile["name"])
    try:
        temp, path = pasta_anexos.exportar(profile_id, name, pasta_anexos.listar_com_pastas_padrao(profile_id))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail="Um anexo mudou enquanto o ZIP era gerado. Tente novamente.") from exc
    return FileResponse(
        path,
        filename=f"{name}.zip",
        media_type="application/zip",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
        background=BackgroundTask(temp.cleanup),
    )


@router.patch("/api/profiles/{profile_id}/files/{artifact_id}", response_model=ArtifactResponse)
async def rename_profile_file(profile_id: str, artifact_id: str, body: ArtifactRename):
    _require_profile(profile_id, writable=True)
    if artifact_id in artifacts.pastas_padrao(profile_id):
        raise HTTPException(status_code=409, detail="A pasta padrão faz parte da estrutura do perfil.")
    row = db.get_artifact(profile_id, artifact_id)
    if not row:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    if row["state"] != "ready":
        raise HTTPException(status_code=409, detail="O arquivo ainda não está disponível.")
    raw_name = body.name.strip()
    if raw_name in ("", ".", "..") or "/" in raw_name or "\\" in raw_name:
        raise HTTPException(status_code=422, detail="Digite um nome de arquivo válido.")
    previous = artifacts.artifact_path(profile_id, artifact_id, row["name"])
    if row["kind"] == "folder" and previous.is_file() and not raw_name.lower().endswith(".zip"):
        raw_name += ".zip"
    name = artifacts.safe_filename(raw_name)
    if name == row["name"]:
        return _artifact_response(row)
    target = artifacts.artifact_path(profile_id, artifact_id, name)
    if not previous.exists():
        raise HTTPException(status_code=404, detail="O arquivo não está no disco.")
    picker_name = artifacts.reserve_picker_name(profile_id, name)
    try:
        previous.rename(target)
        try:
            updated = db.update_artifact(profile_id, artifact_id, name=name, picker_name=picker_name)
            if updated is None:
                raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        except Exception:
            target.rename(previous)
            raise
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Não foi possível renomear o arquivo.") from exc
    artifacts.sync_picker_view(profile_id)
    return _artifact_response(updated)


@router.delete("/api/profiles/{profile_id}/files/{artifact_id}")
async def delete_profile_file(profile_id: str, artifact_id: str, recoverable: bool = False):
    _require_profile(profile_id, writable=True)
    if artifact_id in artifacts.pastas_padrao(profile_id):
        raise HTTPException(status_code=409, detail="A pasta padrão faz parte da estrutura do perfil.")
    row = db.get_artifact(profile_id, artifact_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if row["state"] == "pending" and browser_mgr.is_active(profile_id):
        raise HTTPException(
            status_code=409, detail="Download is still in progress; it cannot be removed yet"
        )
    source = artifacts.artifact_item_dir(profile_id, artifact_id)
    moved = None
    if recoverable and source.is_dir():
        trash = Path.home() / ".Trash" if sys.platform == "darwin" else Path(db.DATA_DIR) / "trash"
        try:
            trash.mkdir(mode=0o700, exist_ok=True)
            moved = trash / f"Clocap-{artifact_id}"
            shutil.move(source, moved)
        except OSError as exc:
            raise HTTPException(status_code=500, detail="Não foi possível mover o item para a Lixeira.") from exc
    try:
        deleted = db.delete_artifact(profile_id, artifact_id)
    except Exception:
        if moved is not None:
            shutil.move(moved, source)
        raise
    if not deleted:
        if moved is not None:
            shutil.move(moved, source)
        raise HTTPException(status_code=404, detail="Artifact not found")
    if not recoverable:
        artifacts.delete_file(profile_id, artifact_id)
    artifacts.sync_picker_view(profile_id)
    return {"ok": True}
