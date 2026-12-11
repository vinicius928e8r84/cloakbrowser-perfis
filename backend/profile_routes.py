from __future__ import annotations

import asyncio
import logging
import mimetypes
import shutil
import subprocess
import sys
from collections.abc import AsyncIterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote_to_bytes
from zipfile import BadZipFile

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask
from starlette.requests import ClientDisconnect

from . import aquecimento_routes, artifacts, catalogo, catalogo_fluxo, catalogo_routes, contingencia
from . import lote_routes
from . import extension_routes, extensions, pasta_de_dados_routes
from . import database as db
from . import compartilhamento_routes, emprestimo_routes, entrada_routes, liberacao_routes, subida_routes
from . import informacoes_usuario_routes, ip_de_origem
from . import pasta_anexos, relatorios_perfil, seletor_anexos
from . import ia_routes, listas_routes, servidor_routes, versao_routes
from cloakbrowser.license import CloakBrowserLicenseError

from .browser_instance import browser_mgr
from .browser_manager import (
    ProfileBusyError,
    SCREENSHOT_FILENAME,
    is_seat_limit_error,
    license_error_detail,
    test_proxy,
)
from .models import (
    ArtifactResponse,
    LaunchResponse,
    ProfileCreate,
    ProfileDuplicateRequest,
    ProfileResponse,
    ProfileStatusResponse,
    ProfileUpdate,
    ProxyTestRequest,
    ProxyTestResponse,
    ReorderRequest,
    TagResponse,
)

logger = logging.getLogger("cloakbrowser.manager")

router = APIRouter()
router.include_router(extension_routes.router)
router.include_router(pasta_de_dados_routes.router)
router.include_router(servidor_routes.router)
router.include_router(versao_routes.router)
router.include_router(entrada_routes.router)
router.include_router(compartilhamento_routes.router)
router.include_router(emprestimo_routes.router)
router.include_router(liberacao_routes.router)
router.include_router(listas_routes.router)
router.include_router(catalogo_routes.router)
router.include_router(subida_routes.router)
router.include_router(aquecimento_routes.router)
router.include_router(lote_routes.router)
router.include_router(ia_routes.router)
router.include_router(informacoes_usuario_routes.router)


def _profile_response(profile: dict, extras: dict | None = None) -> ProfileResponse:
    extras = extras or catalogo.extras_de([profile])[profile["id"]]
    payload = {**profile, **browser_mgr.get_status(profile["id"]), **extras}
    payload["tags"] = [TagResponse(**tag) for tag in profile.get("tags", [])]
    return ProfileResponse(**payload)


@router.get("/api/profiles", response_model=list[ProfileResponse])
async def list_profiles():
    perfis = db.list_profiles()
    extras = catalogo.extras_de(perfis)
    return [_profile_response(profile, extras[profile["id"]]) for profile in perfis]


@router.get("/api/profiles/ip-direto")
async def ip_direto():
    return {"ip": await ip_de_origem.ip_publico()}


@router.post("/api/profiles/test-proxy", response_model=ProxyTestResponse)
async def test_proxy_endpoint(req: ProxyTestRequest):
    try:
        return await test_proxy(req.proxy)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/profiles/contingencia/{categoria}/nome")
async def sugerir_nome_contingencia(categoria: contingencia.Categoria):
    await catalogo_fluxo.antes_de_criar()
    return {"nome": db.sugerir_nome_contingencia(categoria)}


@router.post("/api/profiles", response_model=ProfileResponse, status_code=201)
async def create_profile(req: ProfileCreate):
    data = req.model_dump()
    if not req.contingencia_categoria:
        data.pop("contingencia_categoria", None)
    copy_from = data.pop("extension_copy_from")
    folders = data.pop("extension_folders")
    tags = data.pop("tags", None)
    if tags:
        data["tags"] = [t.model_dump() if hasattr(t, "model_dump") else t for t in tags]
    else:
        data["tags"] = []
    await catalogo_fluxo.antes_de_criar()
    if not req.contingencia_categoria and (refusal := _name_taken(req.name)):
        raise refusal
    if not req.proxy:
        data["creator_ip"] = await ip_de_origem.ip_publico()
    async with catalogo_fluxo.criando(data):
        if copy_from or folders:
            created = await extension_routes.create_with_extensions(data, copy_from, folders)
        else:
            created = db.create_profile(**data)
    return _profile_response(created)


@router.post("/api/profiles/reorder")
async def reorder_profiles(req: ReorderRequest):
    db.reorder_profiles(req.ordered_ids)
    return {"ok": True}


@router.get("/api/profiles/{profile_id}", response_model=ProfileResponse)
async def get_profile(profile_id: str):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _profile_response(profile)


@router.put("/api/profiles/{profile_id}", response_model=ProfileResponse)
async def update_profile(profile_id: str, req: ProfileUpdate):
    current = db.get_profile(profile_id)
    if not current:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(current)
    data = req.model_dump(exclude_unset=True)
    if data.get("name") not in (None, current["name"]) and (
        refusal := _name_taken(data["name"], profile_id)
    ):
        raise refusal
    tags = data.pop("tags", None)
    if tags is not None:
        data["tags"] = [t.model_dump() if hasattr(t, "model_dump") else t for t in tags]
    async with catalogo_fluxo.com_trava(profile_id):
        profile = db.update_profile(profile_id, **data)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if "name" in data:
        artifacts.refresh_picker_bookmarks()
    return _profile_response(profile)


def _name_taken(name: str, exclude_id: str | None = None) -> HTTPException | None:
    other = db.name_conflict(name, exclude_id=exclude_id)
    if other is None:
        return None
    archived = other["archived_at"] is not None
    message = f"Já existe um perfil {'arquivado ' if archived else ''}chamado {other['name']}."
    detail = {"message": message, "archived_profile": {"id": other["id"], "name": other["name"]} if archived else None}
    return HTTPException(status_code=409, detail=detail)


def _not_archived(profile: dict) -> dict:
    if profile["archived_at"]:
        raise HTTPException(
            status_code=409, detail="Este perfil está arquivado. Desarquive para usar."
        )
    return profile


@router.post("/api/profiles/{profile_id}/archive", response_model=ProfileResponse)
async def archive_profile(profile_id: str):
    if not db.get_profile(profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile_id in browser_mgr.running:
        await browser_mgr.stop(profile_id)
    try:
        async with catalogo_fluxo.com_trava(profile_id, enviar=False):
            async with browser_mgr.hold_stopped(profile_id):
                archived = db.archive_profile(profile_id)
    except ProfileBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _profile_response(archived)


@router.post("/api/profiles/{profile_id}/unarchive", response_model=ProfileResponse)
async def unarchive_profile(profile_id: str):
    if not db.get_profile(profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    async with catalogo_fluxo.com_trava(profile_id, enviar=False):
        unarchived = db.unarchive_profile(profile_id)
    return _profile_response(unarchived)


_RESET_STATE_FILES = [
    "Cookies", "Cookies-journal",
    "History", "History-journal", "History Provider Cache",
    "Login Data", "Login Data-journal",
    "Favicons", "Favicons-journal",
    "Shortcuts", "Shortcuts-journal",
    "Top Sites", "Top Sites-journal",
    "Visited Links",
    "Network Action Predictor", "Network Action Predictor-journal",
    "TransportSecurity",
    "Current Session", "Current Tabs",
    "Last Session", "Last Tabs",
    "affiliation_db", "coupon_db",
    "DownloadMetadata",
]
_RESET_STATE_DIRS = [
    "Cache", "Code Cache", "GPUCache",
    "Service Worker", "Service Worker/CacheStorage",
    "Local Storage", "Session Storage",
    "IndexedDB", "databases",
    "blob_storage",
    "File System",
    "GCM Store",
    "Extension Rules", "Extension Scripts", "Extension State",
    "Platform Notifications",
]


@router.post("/api/profiles/{profile_id}/reset", response_model=ProfileResponse)
async def reset_profile(profile_id: str):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)

    if profile_id in browser_mgr.running:
        await browser_mgr.stop(profile_id)

    user_data_dir = Path(profile["user_data_dir"])
    default_dir = user_data_dir / "Default"
    try:
        async with catalogo_fluxo.com_trava(profile_id), browser_mgr.hold_stopped(profile_id):
            if default_dir.exists():
                for fname in _RESET_STATE_FILES:
                    (default_dir / fname).unlink(missing_ok=True)
                for dname in _RESET_STATE_DIRS:
                    shutil.rmtree(default_dir / dname, ignore_errors=True)
            updated = db.reset_profile(profile_id)
    except ProfileBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to reset profile")
    return _profile_response(updated)


_DUPLICATE_SKIP_FILES = frozenset({
    "SingletonLock", "SingletonCookie", "SingletonSocket", SCREENSHOT_FILENAME,
})


def _copy_browser_state(src_dir: Path, dst_dir: Path) -> None:
    shutil.copytree(
        src_dir,
        dst_dir,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=lambda _dir, names: [n for n in names if n in _DUPLICATE_SKIP_FILES],
    )


async def _copy_browser_state_to_completion(src_dir: Path, dst_dir: Path) -> None:
    worker = asyncio.ensure_future(asyncio.to_thread(_copy_browser_state, src_dir, dst_dir))
    cancelled: asyncio.CancelledError | None = None
    while not worker.done():
        try:
            await asyncio.shield(worker)
        except asyncio.CancelledError as exc:
            cancelled = exc
        except Exception:
            pass
    if cancelled is not None:
        if not worker.cancelled():
            worker.exception()
        raise cancelled
    worker.result()


@router.post("/api/profiles/{profile_id}/duplicate", response_model=ProfileResponse, status_code=201)
async def duplicate_profile(profile_id: str, req: ProfileDuplicateRequest | None = None):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)
    include_state = bool(req and req.include_browser_state)
    clone_id = db.new_profile_id()
    creator_ip = None if profile.get("proxy") else await ip_de_origem.ip_publico()

    if not include_state:
        async with catalogo_fluxo.duplicando(profile_id, clone_id):
            profile = db.get_profile(profile_id)
            clone = db.duplicate_profile(profile_id, new_id=clone_id, creator_ip=creator_ip)
            if not clone:
                raise HTTPException(status_code=500, detail="Failed to duplicate profile")
            extensions.copy_all(profile, clone)
        return _profile_response(clone)

    if browser_mgr.is_active(profile_id):
        raise HTTPException(
            status_code=409, detail="Stop the profile before duplicating its browser state"
        )

    src_dir = Path(profile["user_data_dir"])
    dst_dir = Path(db.user_data_dir_for(clone_id))
    try:
        async with catalogo_fluxo.duplicando(profile_id, clone_id), browser_mgr.hold_stopped(profile_id):
            if src_dir.is_dir():
                await _copy_browser_state_to_completion(src_dir, dst_dir)
            clone = db.duplicate_profile(profile_id, new_id=clone_id, creator_ip=creator_ip)
    except HTTPException:
        raise
    except ProfileBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except asyncio.CancelledError:
        shutil.rmtree(dst_dir, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(dst_dir, ignore_errors=True)
        logger.exception("Failed to duplicate browser state of %s", profile_id)
        detail = (
            f"Failed to copy browser state: {exc}"
            if isinstance(exc, OSError)
            else "Failed to duplicate profile"
        )
        raise HTTPException(status_code=500, detail=detail) from exc
    if not clone:
        shutil.rmtree(dst_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail="Failed to duplicate profile")
    extensions.copy_all(profile, clone)
    return _profile_response(clone)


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


@router.get("/api/profiles/{profile_id}/files", response_model=list[ArtifactResponse])
def list_profile_files(profile_id: str, include_default_folders: bool = False):
    _require_profile(profile_id)
    rows = pasta_anexos.listar_com_pastas_padrao(profile_id) if include_default_folders else db.list_artifacts(profile_id)
    return [_artifact_response(row) for row in rows]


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


class ArtifactRename(BaseModel):
    name: str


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


@router.post("/api/profiles/{profile_id}/launch", response_model=LaunchResponse)
async def launch_profile(profile_id: str):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)
    if profile_id in browser_mgr.running:
        raise HTTPException(status_code=409, detail="Profile is already running")

    try:
        running = await browser_mgr.launch(profile)
    except HTTPException:
        raise
    except CloakBrowserLicenseError as exc:
        logger.warning("License denial launching profile %s: %s", profile_id, exc)
        detail = license_error_detail(exc)
        raise HTTPException(status_code=402 if is_seat_limit_error(exc) else 403, detail=detail)
    except ProfileBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error(
            "Failed to launch profile %s: %s", profile_id, exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Failed to launch browser")

    return LaunchResponse(
        profile_id=profile_id,
        status="running",
        runtime_mode=browser_mgr.runtime.runtime_mode,
        viewer_mode=browser_mgr.runtime.viewer_mode,
        vnc_ws_port=running.ws_port,
        display=f":{running.display}" if running.display is not None else None,
        cdp_url=f"/api/profiles/{profile_id}/cdp",
    )


@router.post("/api/profiles/{profile_id}/stop")
async def stop_profile(profile_id: str):
    if profile_id not in browser_mgr.running:
        raise HTTPException(status_code=404, detail="Profile is not running")
    await browser_mgr.stop(profile_id)
    return {"ok": True}


@router.get("/api/profiles/{profile_id}/status", response_model=ProfileStatusResponse)
async def get_profile_status(profile_id: str):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    status = browser_mgr.get_status(profile_id)
    return ProfileStatusResponse(**status)
