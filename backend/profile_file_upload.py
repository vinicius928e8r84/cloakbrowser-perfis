from __future__ import annotations

import asyncio
import logging
import mimetypes
import subprocess
import sys
from collections.abc import AsyncIterable, Callable
from pathlib import Path
from urllib.parse import unquote_to_bytes
from zipfile import BadZipFile

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.requests import ClientDisconnect

from . import artifacts
from . import database as db
from . import pasta_anexos, seletor_anexos

from .models import (
    ArtifactResponse,
)

from .profile_file_helpers import NestedDestination, _artifact_response, _nested_destination, _publish_nested, _require_profile

logger = logging.getLogger("cloakbrowser.manager")
router = APIRouter()


def _content_length(request: Request) -> int | None:
    try:
        return int(request.headers["content-length"])
    except (KeyError, ValueError):
        return None


_GENERIC_BODY_TYPES = {"application/octet-stream", "application/x-www-form-urlencoded"}


def _upload_content_type(request: Request, name: str) -> str | None:
    declared = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if declared and declared not in _GENERIC_BODY_TYPES:
        return declared
    return mimetypes.guess_type(name)[0] or declared or None


@router.post("/api/profiles/{profile_id}/files", response_model=ArtifactResponse, status_code=201)
async def upload_profile_file(profile_id: str, request: Request, folder_id: str | None = None, path: str = ""):
    _require_profile(profile_id, writable=True)
    destination = _nested_destination(profile_id, folder_id, path)
    encoded_name = request.headers.get("x-file-name")
    if encoded_name is None:
        raise HTTPException(
            status_code=400, detail="X-File-Name header (the URL-encoded file name) is required"
        )
    name = artifacts.safe_filename(
        unquote_to_bytes(encoded_name.encode("latin-1")).decode("utf-8", "replace")
    )
    kind = "folder" if request.headers.get("x-attachment-kind") == "folder" and name.lower().endswith(".zip") else "upload"
    return await _store_profile_file(
        profile_id, name, request.stream(), _content_length(request), kind, _upload_content_type(request, name), destination,
    )


async def _store_profile_file(
    profile_id: str, name: str, chunks: AsyncIterable[bytes], declared: int | None,
    kind: str, content_type: str | None, destination: NestedDestination | None = None,
    cloud_origin: Callable[[], tuple[str, str]] | None = None,
):
    stop_sending = {"Connection": "close"}
    if declared is not None and declared > artifacts.MAX_ARTIFACT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"upload exceeds {artifacts.MAX_ARTIFACT_BYTES} bytes",
            headers=stop_sending,
        )
    artifact_id = db.new_artifact_id()
    try:
        if destination is None:
            artifacts.check_quota(profile_id, declared or 0)
    except artifacts.ArtifactQuotaExceeded as exc:
        raise HTTPException(status_code=507, detail=str(exc), headers=stop_sending) from exc
    try:
        size = await artifacts.save_stream(profile_id, artifact_id, name, chunks)
    except artifacts.ArtifactTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc), headers=stop_sending) from exc
    except ClientDisconnect as exc:
        raise HTTPException(status_code=400, detail="client disconnected during upload") from exc
    except OSError as exc:
        logger.exception("Failed to store upload for profile %s", profile_id)
        raise HTTPException(status_code=500, detail=f"Failed to store upload: {exc}") from exc

    if kind == "folder":
        transport = artifacts.artifact_path(profile_id, artifact_id, name)
        try:
            directory = await asyncio.to_thread(pasta_anexos.pasta_item, transport)
            name = artifacts.safe_filename(name[:-4], fallback="Pasta")
            staged_folder = artifacts.artifact_path(profile_id, artifact_id, name)
            if directory != staged_folder:
                directory.rename(staged_folder)
            size = sum(item.stat().st_size for item in staged_folder.rglob("*") if item.is_file())
            transport.unlink()
            content_type = None
        except (BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
            artifacts.delete_file(profile_id, artifact_id)
            raise HTTPException(status_code=422, detail="Não foi possível salvar a estrutura da pasta.") from exc

    if destination is not None:
        try:
            return _publish_nested(profile_id, destination, artifacts.artifact_path(profile_id, artifact_id, name), size)
        finally:
            artifacts.delete_file(profile_id, artifact_id)

    try:
        artifacts.check_quota(profile_id, size)
    except artifacts.ArtifactQuotaExceeded as exc:
        artifacts.delete_file(profile_id, artifact_id)
        raise HTTPException(status_code=507, detail=str(exc)) from exc

    try:
        row = db.create_artifact(
            artifact_id, profile_id, name, size, kind=kind, content_type=content_type,
            picker_name=artifacts.reserve_picker_name(profile_id, name),
            **({"cloud_origin": cloud_origin()} if cloud_origin else {}),
        )
    except Exception as exc:
        artifacts.delete_file(profile_id, artifact_id)
        logger.exception("Failed to record upload for profile %s", profile_id)
        raise HTTPException(status_code=500, detail=f"Failed to record upload: {exc}") from exc
    artifacts.sync_picker_view(profile_id)
    return _artifact_response(row)


def _require_local_picker(request: Request) -> None:
    local = {"127.0.0.1", "localhost", "::1"}
    origin = f"{request.url.scheme}://{request.url.netloc}"
    if sys.platform != "darwin" or not request.client or request.client.host not in local \
            or request.url.hostname not in local or request.headers.get("origin") != origin:
        raise HTTPException(status_code=403, detail="Abra o seletor pelo painel local do Mac.")


async def _open_attachment_picker() -> list[Path]:
    if seletor_anexos.selecionando.locked():
        raise HTTPException(status_code=409, detail="O seletor já está aberto.")
    async with seletor_anexos.selecionando:
        try:
            return await asyncio.to_thread(seletor_anexos.abrir)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise HTTPException(status_code=503, detail="Não foi possível abrir o seletor do Mac.") from exc


@router.post("/api/profiles/attachments/pick-draft")
async def pick_draft_files(request: Request):
    _require_local_picker(request)
    chosen = await _open_attachment_picker()
    boundary = seletor_anexos.limite_multipart()
    return StreamingResponse(
        seletor_anexos.resposta_rascunho(chosen, boundary),
        media_type=f"multipart/form-data; boundary={boundary}",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/api/profiles/{profile_id}/files/pick")
async def pick_profile_files(profile_id: str, request: Request, folder_id: str | None = None, path: str = ""):
    _require_local_picker(request)
    _require_profile(profile_id, writable=True)
    destination = _nested_destination(profile_id, folder_id, path)
    chosen = await _open_attachment_picker()
    added = []
    errors = []
    for path in chosen:
        try:
            _require_profile(profile_id, writable=True)
            name = artifacts.safe_filename(path.name or "Pasta")
            if path.is_dir():
                added.append(await _store_picked_folder(profile_id, path, name, destination))
            elif path.is_file():
                added.append(await _store_profile_file(
                    profile_id, name, seletor_anexos.blocos(path), path.stat().st_size,
                    "upload", mimetypes.guess_type(name)[0], destination,
                ))
            else:
                raise OSError("Unsupported attachment")
        except (OSError, artifacts.ArtifactQuotaExceeded, artifacts.ArtifactTooLarge, HTTPException) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else (
                str(exc) if isinstance(exc, (artifacts.ArtifactTooLarge, artifacts.ArtifactQuotaExceeded))
                else "Não foi possível ler o item."
            )
            errors.append(f"{path.name}: {detail}")
    return {"files": added, "errors": errors}


async def _store_picked_folder(profile_id: str, path: Path, name: str, destination: NestedDestination | None = None):
    if destination is None:
        artifacts.check_quota(profile_id)
    artifact_id = db.new_artifact_id()
    dest = artifacts.artifact_path(profile_id, artifact_id, name)
    try:
        size = await asyncio.to_thread(seletor_anexos.copiar_pasta, path, dest)
        if destination is not None:
            result = _publish_nested(profile_id, destination, dest, size)
            artifacts.delete_file(profile_id, artifact_id)
            return result
        _require_profile(profile_id, writable=True)
        artifacts.check_quota(profile_id, size)
        row = db.create_artifact(
            artifact_id, profile_id, name, size, kind="folder",
            picker_name=artifacts.reserve_picker_name(profile_id, name),
        )
    except BaseException:
        artifacts.delete_file(profile_id, artifact_id)
        raise
    artifacts.sync_picker_view(profile_id)
    return _artifact_response(row)
