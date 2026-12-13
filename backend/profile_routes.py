from __future__ import annotations

import asyncio
import logging
import mimetypes
import shutil
from pathlib import Path
from urllib.parse import unquote_to_bytes

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.requests import ClientDisconnect

from . import aquecimento_routes, artifacts, catalogo, catalogo_fluxo, catalogo_routes
from . import pastas_acesso, crm_identidade, acesso_perfis, crm_erros, subdivisoes_perfis, pasta_pessoal, crm_routes
from . import lote_routes
from . import extension_routes, extensions, pasta_de_dados_routes
from . import database as db
from . import compartilhamento_routes, emprestimo_routes, entrada_routes, liberacao_routes, subida_routes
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
router.include_router(crm_routes.router)


def _profile_response(profile: dict, extras: dict | None = None) -> ProfileResponse:
    extras = extras or catalogo.extras_de([profile])[profile["id"]]
    payload = {**profile, **browser_mgr.get_status(profile["id"]), **extras}
    payload["tags"] = [TagResponse(**tag) for tag in profile.get("tags", [])]
    return ProfileResponse(**payload)


@router.get("/api/profiles", response_model=list[ProfileResponse])
async def list_profiles(request: Request):
    perfis = pastas_acesso.visiveis(request, db.list_profiles())
    extras = catalogo.extras_de(perfis)
    return [_profile_response(profile, extras[profile["id"]]) for profile in perfis]


@router.post("/api/profiles/test-proxy", response_model=ProxyTestResponse)
async def test_proxy_endpoint(req: ProxyTestRequest):
    try:
        return await test_proxy(req.proxy)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/profiles", response_model=ProfileResponse, status_code=201)
async def create_profile(req: ProfileCreate, request: Request):
    pessoa = crm_identidade.pessoa_atual(request)
    pessoal = not req.grupo and (not pessoa.get("virtual") or "grupo" in req.model_fields_set)
    with db.get_db() as conn, crm_erros.traduzindo():
        if pessoal:
            if req.subdivisao:
                raise crm_erros.Invalido("Selecione um grupo para a subdivisão.")
        elif req.grupo and not acesso_perfis.e_admin(pessoa):
            pastas = acesso_perfis.pastas_da_pessoa(conn, pessoa["id"])
            if not acesso_perfis.permite_pasta(pastas, req.grupo, req.subdivisao):
                raise crm_erros.Proibido("Você não tem acesso a esta subdivisão.")
        if req.grupo:
            subdivisoes_perfis.obter_destino(conn, req.grupo, req.subdivisao)
    data = req.model_dump()
    if pessoal:
        data["titular_pessoal"] = pessoa["id"]
    copy_from = data.pop("extension_copy_from")
    if copy_from:
        pastas_acesso.conferir_perfis(request, [copy_from])
    folders = data.pop("extension_folders")
    tags = data.pop("tags", None)
    if tags:
        data["tags"] = [t.model_dump() if hasattr(t, "model_dump") else t for t in tags]
    else:
        data["tags"] = []
    if not pessoal:
        await catalogo_fluxo.antes_de_criar()
    if refusal := _name_taken(req.name, pessoa):
        raise refusal
    with crm_erros.traduzindo():
        async with catalogo_fluxo.criando(data):
            if copy_from or folders:
                created = await extension_routes.create_with_extensions(data, copy_from, folders)
            else:
                created = db.create_profile(**data)
    if not pessoa.get("virtual"):
        with db.get_db() as conn, conn:
            conn.execute("UPDATE profiles SET owner_person_id=? WHERE id=?", (pessoa["id"], created["id"]))
    return _profile_response(created)


@router.post("/api/profiles/reorder")
async def reorder_profiles(req: ReorderRequest, request: Request):
    pastas_acesso.conferir_perfis(request, req.ordered_ids, "usar")
    db.reorder_profiles(req.ordered_ids)
    return {"ok": True}


@router.get("/api/profiles/{profile_id}", response_model=ProfileResponse)
async def get_profile(profile_id: str):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _profile_response(profile)


@router.put("/api/profiles/{profile_id}", response_model=ProfileResponse)
async def update_profile(profile_id: str, req: ProfileUpdate, request: Request):
    current = db.get_profile(profile_id)
    if not current:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(current)
    data = req.model_dump(exclude_unset=True)
    if data.get("name") not in (None, current["name"]) and (
        refusal := _name_taken(data["name"], crm_identidade.pessoa_atual(request), profile_id)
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


def _name_taken(name: str, pessoa: dict, exclude_id: str | None = None) -> HTTPException | None:
    other = db.name_conflict(name, exclude_id=exclude_id)
    if other is None:
        return None
    with db.get_db() as conn:
        if not acesso_perfis.pode_ver_perfil(conn, pessoa, other["id"]):
            return HTTPException(status_code=409, detail="Escolha outro nome para o perfil.")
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
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile["archived_at"]:
        return _profile_response(profile)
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
async def duplicate_profile(profile_id: str, request: Request, req: ProfileDuplicateRequest | None = None):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)
    include_state = bool(req and req.include_browser_state)
    clone_id = db.new_profile_id()

    if not include_state:
        async with catalogo_fluxo.duplicando(profile_id, clone_id):
            profile = db.get_profile(profile_id)
            clone = db.duplicate_profile(profile_id, new_id=clone_id, autor_copia=crm_identidade.pessoa_atual(request)["id"])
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
            clone = db.duplicate_profile(profile_id, new_id=clone_id, autor_copia=crm_identidade.pessoa_atual(request)["id"])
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
        container_path=str(artifacts.artifact_path(row["profile_id"], row["id"], row["name"])),
    )


def _require_profile(profile_id: str, *, writable: bool = False) -> dict:
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _not_archived(profile) if writable else profile


@router.get("/api/profiles/{profile_id}/files", response_model=list[ArtifactResponse])
async def list_profile_files(profile_id: str):
    _require_profile(profile_id)
    return [_artifact_response(row) for row in db.list_artifacts(profile_id)]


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
async def upload_profile_file(profile_id: str, request: Request):
    _require_profile(profile_id, writable=True)
    encoded_name = request.headers.get("x-file-name")
    if encoded_name is None:
        raise HTTPException(
            status_code=400, detail="X-File-Name header (the URL-encoded file name) is required"
        )
    name = artifacts.safe_filename(
        unquote_to_bytes(encoded_name.encode("latin-1")).decode("utf-8", "replace")
    )
    stop_sending = {"Connection": "close"}
    declared = _content_length(request)
    if declared is not None and declared > artifacts.MAX_ARTIFACT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"upload exceeds {artifacts.MAX_ARTIFACT_BYTES} bytes",
            headers=stop_sending,
        )
    artifact_id = db.new_artifact_id()
    try:
        artifacts.check_quota(profile_id, declared or 0)
    except artifacts.ArtifactQuotaExceeded as exc:
        raise HTTPException(status_code=507, detail=str(exc), headers=stop_sending) from exc
    try:
        size = await artifacts.save_stream(profile_id, artifact_id, name, request.stream())
    except artifacts.ArtifactTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc), headers=stop_sending) from exc
    except ClientDisconnect as exc:
        raise HTTPException(status_code=400, detail="client disconnected during upload") from exc
    except OSError as exc:
        logger.exception("Failed to store upload for profile %s", profile_id)
        raise HTTPException(status_code=500, detail=f"Failed to store upload: {exc}") from exc

    try:
        artifacts.check_quota(profile_id, size)
    except artifacts.ArtifactQuotaExceeded as exc:
        artifacts.delete_file(profile_id, artifact_id)
        raise HTTPException(status_code=507, detail=str(exc)) from exc

    try:
        row = db.create_artifact(
            artifact_id, profile_id, name, size, kind="upload",
            content_type=_upload_content_type(request, name),
            picker_name=artifacts.reserve_picker_name(profile_id, name),
        )
    except Exception as exc:
        artifacts.delete_file(profile_id, artifact_id)
        logger.exception("Failed to record upload for profile %s", profile_id)
        raise HTTPException(status_code=500, detail=f"Failed to record upload: {exc}") from exc
    artifacts.sync_picker_view(profile_id)
    return _artifact_response(row)


@router.get("/api/profiles/{profile_id}/files/{artifact_id}")
async def download_profile_file(profile_id: str, artifact_id: str):
    _require_profile(profile_id)
    row = db.get_artifact(profile_id, artifact_id)
    if not row:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if row["state"] == "pending":
        raise HTTPException(status_code=409, detail="Download is still in progress")
    path = artifacts.artifact_path(profile_id, artifact_id, row["name"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact bytes are missing")
    return FileResponse(
        path,
        filename=row["name"],
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.delete("/api/profiles/{profile_id}/files/{artifact_id}")
async def delete_profile_file(profile_id: str, artifact_id: str):
    _require_profile(profile_id, writable=True)
    row = db.get_artifact(profile_id, artifact_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if row["state"] == "pending" and browser_mgr.is_active(profile_id):
        raise HTTPException(
            status_code=409, detail="Download is still in progress; it cannot be removed yet"
        )
    if not db.delete_artifact(profile_id, artifact_id):
        raise HTTPException(status_code=404, detail="Artifact not found")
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
