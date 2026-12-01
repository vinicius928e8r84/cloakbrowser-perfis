from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from . import database as db
from . import extensions

router = APIRouter()

_PICKER_SCRIPT = 'POSIX path of (choose folder with prompt "Escolha a pasta da extensão")'


class FolderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    folder: str


class UpdateRequest(FolderRequest):
    entry: str


class EntryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry: str


class CopyRequest(EntryRequest):
    profile_ids: list[str]


class ExtensionAdded(BaseModel):
    entry: str
    ext_id: str | None
    name: str
    version: str
    key_created: bool


class CopyResult(BaseModel):
    profile_id: str
    result: str


def _added(info: extensions.Extension) -> ExtensionAdded:
    return ExtensionAdded(
        entry=info.entry,
        ext_id=info.ext_id,
        name=info.name,
        version=info.version,
        key_created=info.key_created,
    )


def _profile(profile_id: str) -> dict:
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil não encontrado.")
    return profile


def _writable(profile_id: str) -> dict:
    profile = _profile(profile_id)
    if profile.get("archived_at"):
        raise HTTPException(status_code=409, detail="Este perfil está arquivado. Desarquive para usar.")
    return profile


async def choose_folder() -> str | None:
    if sys.platform != "darwin":
        raise HTTPException(status_code=501, detail="A janela de escolher pasta só existe no Mac. Digite o caminho da pasta.")
    process = await asyncio.create_subprocess_exec(
        "osascript", "-e", _PICKER_SCRIPT,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    out, _ = await process.communicate()
    if process.returncode != 0:
        return None
    return out.decode("utf-8").strip() or None


async def _run(func, *args):
    try:
        return await asyncio.to_thread(func, *args)
    except extensions.ExtensionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/extensions/pick-folder")
async def pick_folder():
    return {"path": await choose_folder()}


@router.get("/api/profiles/{profile_id}/extensions")
async def list_extensions(profile_id: str):
    profile = _profile(profile_id)
    return await asyncio.to_thread(extensions.list_for, profile, db.list_profiles())


@router.post("/api/profiles/{profile_id}/extensions", response_model=ExtensionAdded, status_code=201)
async def add_extension(profile_id: str, req: FolderRequest):
    return _added(await _run(extensions.add, _writable(profile_id), req.folder))


@router.post("/api/profiles/{profile_id}/extensions/update", response_model=ExtensionAdded)
async def update_extension(profile_id: str, req: UpdateRequest):
    return _added(await _run(extensions.update, _writable(profile_id), req.entry, req.folder))


@router.post("/api/profiles/{profile_id}/extensions/remove")
async def remove_extension(profile_id: str, req: EntryRequest):
    await _run(extensions.remove, _writable(profile_id), req.entry)
    return {"ok": True}


@router.post("/api/profiles/{profile_id}/extensions/copy", response_model=list[CopyResult])
async def copy_extension(profile_id: str, req: CopyRequest):
    source = _profile(profile_id)
    results = []
    for target_id in req.profile_ids:
        target = _writable(target_id)
        results.append(CopyResult(profile_id=target_id, result=await _run(extensions.copy_to, source, req.entry, target)))
    return results


async def create_with_extensions(data: dict, copy_from: str | None, folders: list[str]) -> dict:
    source = _profile(copy_from) if copy_from else None
    for folder in folders:
        await _run(extensions.read_manifest, Path(folder).expanduser())
    profile = db.create_profile(**data)
    if source:
        await _run(extensions.copy_all, source, profile)
    for folder in folders:
        await _run(extensions.add, profile, folder)
    return db.get_profile(profile["id"])
