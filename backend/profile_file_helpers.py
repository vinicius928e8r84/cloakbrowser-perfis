from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

from fastapi import HTTPException

from . import artifacts
from . import database as db
from . import pasta_anexos

from .models import (
    ArtifactResponse,
)

def _not_archived(profile: dict) -> dict:
    if profile["archived_at"]:
        raise HTTPException(
            status_code=409, detail="Este perfil está arquivado. Desarquive para usar."
        )
    return profile


def _artifact_response(row: dict) -> ArtifactResponse:
    return ArtifactResponse(
        **row,
        default_folder=row["id"] in artifacts.pastas_padrao(row["profile_id"]),
        container_path=str(artifacts.artifact_path(row["profile_id"], row["id"], row["name"])),
    )


def _require_profile(profile_id: str, *, writable: bool = False) -> dict:
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _not_archived(profile) if writable else profile


def _attachment_folder(profile_id: str, artifact_id: str):
    _require_profile(profile_id)
    row = db.get_artifact(profile_id, artifact_id)
    if not row or row["kind"] != "folder" or row["state"] != "ready":
        raise HTTPException(status_code=404, detail="Pasta não encontrada.")
    source = artifacts.artifact_path(profile_id, artifact_id, row["name"])
    try:
        return pasta_anexos.pasta_item(source).resolve()
    except (BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise HTTPException(status_code=409, detail="Não foi possível abrir a pasta anexada.") from exc


@dataclass(frozen=True)
class NestedDestination:
    folder_id: str
    path: str
    device: int
    inode: int


def _nested_destination(profile_id: str, folder_id: str | None, path: str) -> NestedDestination | None:
    if folder_id is None:
        if path:
            raise HTTPException(status_code=422, detail="Informe a pasta de destino.")
        return None
    root = _attachment_folder(profile_id, folder_id)
    try:
        folder = pasta_anexos.dentro_da_pasta(root, path)
        if folder.is_dir():
            info = folder.stat()
            return NestedDestination(folder_id, path, info.st_dev, info.st_ino)
    except FileNotFoundError:
        pass
    raise HTTPException(status_code=404, detail="Pasta de destino não encontrada.")


def _publish_nested(profile_id: str, destination: NestedDestination, staged: Path, size: int):
    _require_profile(profile_id, writable=True)
    if _nested_destination(profile_id, destination.folder_id, destination.path) != destination:
        raise HTTPException(status_code=409, detail="A pasta de destino mudou durante o envio.")
    root = _attachment_folder(profile_id, destination.folder_id)
    parent = pasta_anexos.dentro_da_pasta(root, destination.path)
    current_size = sum(item.stat().st_size for item in root.rglob("*") if not item.is_symlink() and item.is_file())
    total_size = current_size + size
    try:
        artifacts.check_quota(profile_id, total_size, replacing=destination.folder_id)
    except artifacts.ArtifactQuotaExceeded as exc:
        raise HTTPException(status_code=507, detail=str(exc)) from exc

    target = parent / staged.name
    extension = "" if staged.is_dir() else staged.suffix
    stem = staged.name[:-len(extension)] if extension else staged.name
    counter = 2
    while target.exists() or target.is_symlink():
        candidate = artifacts.safe_filename(f"{stem} ({counter}){extension}")
        target = parent / (candidate if f" ({counter})" in candidate else artifacts.safe_filename(f"({counter}) {staged.name}"))
        counter += 1
    try:
        staged.rename(target)
        try:
            row = db.update_artifact(profile_id, destination.folder_id, size=total_size)
            if row is None:
                raise HTTPException(status_code=404, detail="Pasta de destino não encontrada.")
        except Exception:
            target.rename(staged)
            raise
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Não foi possível salvar o item na pasta.") from exc
    return _artifact_response(row)
