from __future__ import annotations

import shutil
import unicodedata
from sqlite3 import IntegrityError
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from . import artifacts
from . import database as db


def listar_com_pastas_padrao(profile_id: str) -> list[dict]:
    rows = db.list_artifacts(profile_id)
    standard = []
    for artifact_id, name in artifacts.pastas_padrao(profile_id).items():
        row = next((item for item in rows if item["id"] == artifact_id), None)
        if row is None:
            row = _pasta_com_mesmo_nome(profile_id, rows, name)
        if row is None:
            path = artifacts.artifact_path(profile_id, artifact_id, name)
            path.mkdir(parents=True, exist_ok=True)
            try:
                row = db.create_artifact(
                    artifact_id, profile_id, name, 0, kind="folder",
                    picker_name=artifacts.reserve_picker_name(profile_id, name),
                )
            except IntegrityError:
                row = db.get_artifact(profile_id, artifact_id)
                if row is None:
                    raise
        standard.append(row)
    ids = {row["id"] for row in standard}
    return standard + [row for row in rows if row["id"] not in ids]


def categoria_da_pasta(profile_id: str, artifact_id: str) -> str | None:
    rows = db.list_artifacts(profile_id)
    by_id = {row["id"]: row for row in rows}
    for default_id, name in artifacts.pastas_padrao(profile_id).items():
        row = by_id.get(default_id) or _pasta_com_mesmo_nome(profile_id, rows, name)
        if row is not None and row["id"] == artifact_id:
            return name
    return None


def _pasta_com_mesmo_nome(profile_id: str, rows: list[dict], name: str) -> dict | None:
    for row in rows:
        if row["kind"] != "folder" or row["state"] != "ready":
            continue
        path = artifacts.artifact_path(profile_id, row["id"], row["name"])
        label = row["name"] if path.is_dir() else row["name"].removesuffix(".zip").removesuffix(".ZIP")
        if unicodedata.normalize("NFC", label).casefold() == name.casefold() and path.exists():
            return row
    return None


def nome(profile_id: str, profile_name: str) -> str:
    marker = artifacts.artifact_dir(profile_id) / ".folder-name"
    if marker.is_file():
        return artifacts.safe_filename(marker.read_text(encoding="utf-8"), fallback="Perfil")
    return artifacts.safe_filename(profile_name, fallback="Perfil")


def renomear(profile_id: str, value: str) -> str:
    folder_name = artifacts.safe_filename(value, fallback="Perfil")
    parent = artifacts.artifact_dir(profile_id)
    parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=parent, delete=False) as marker:
        marker.write(folder_name)
    temp = Path(marker.name)
    try:
        temp.replace(parent / ".folder-name")
    finally:
        temp.unlink(missing_ok=True)
    return folder_name


def _nome_disponivel(name: str, used: set[str]) -> str:
    base = PurePosixPath(name)
    candidate = name
    index = 2
    while candidate.casefold() in used:
        candidate = f"{base.stem} ({index}){base.suffix}"
        index += 1
    used.add(candidate.casefold())
    return candidate


def _copiar_pasta(archive: ZipFile, source: Path, prefix: str, limit: int) -> int | None:
    try:
        nested = ZipFile(source)
    except BadZipFile:
        return None
    with nested:
        members = nested.infolist()
        size = sum(member.file_size for member in members)
        if not members or len(members) > 10_000 or size > limit:
            return None
        targets = []
        used = set()
        for member in members:
            path = member.filename.rstrip("/")
            parts = path.split("/")
            if any(not part or artifacts.safe_filename(part) != part for part in parts):
                return None
            # The attachment's current name is the folder name in the export.
            if len(parts) == 1:
                if member.is_dir():
                    continue
                return None
            target = f"{prefix}/{'/'.join(parts[1:])}"
            if target.casefold() in used or member.flag_bits & 1:
                return None
            used.add(target.casefold())
            targets.append((member, target))
        archive.writestr(f"{prefix}/", b"")
        for member, target in targets:
            if member.is_dir():
                archive.writestr(f"{target}/", b"")
            else:
                with nested.open(member) as src, archive.open(target, "w", force_zip64=True) as dest:
                    shutil.copyfileobj(src, dest)
        return size


def exportar(profile_id: str, folder_name: str, rows: list[dict]) -> tuple[TemporaryDirectory, Path]:
    temp = TemporaryDirectory(prefix="clocap-attachments-")
    output = Path(temp.name) / "attachments.zip"
    remaining = artifacts.MAX_PROFILE_ARTIFACT_BYTES
    used: set[str] = set()
    try:
        with ZipFile(output, "w", compression=ZIP_STORED) as archive:
            archive.writestr(f"{folder_name}/", b"")
            for row in rows:
                if row["state"] != "ready":
                    continue
                name = artifacts.safe_filename(row["name"])
                source = artifacts.artifact_path(profile_id, row["id"], name)
                materializada = pasta_materializada(source) if row["kind"] == "folder" else None
                if materializada is not None:
                    display_name = name if source.is_dir() else (name[:-4] if name.lower().endswith(".zip") else name)
                    adicionar_arvore(archive, materializada, f"{folder_name}/{_nome_disponivel(display_name or 'Pasta', used)}")
                    continue
                if row["kind"] == "folder":
                    subfolder = _nome_disponivel(name.removesuffix(".zip").removesuffix(".ZIP") or name, used)
                    size = _copiar_pasta(archive, source, f"{folder_name}/{subfolder}", min(remaining, artifacts.MAX_ARTIFACT_BYTES))
                    if size is not None:
                        remaining -= size
                        continue
                    used.remove(subfolder.casefold())
                archive.write(source, f"{folder_name}/{_nome_disponivel(name, used)}")
    except BaseException:
        temp.cleanup()
        raise
    return temp, output


def pasta_item(source: Path) -> Path:
    existing = pasta_materializada(source)
    if existing is not None:
        return existing
    if not source.is_file():
        raise FileNotFoundError(source)
    # Keep the original legacy attachment available and materialize a safe browsable copy once.
    target = source.parent / ".folder-contents"
    with TemporaryDirectory(dir=source.parent, prefix=".folder-opening-") as tmp:
        contents = Path(tmp) / "contents"
        contents.mkdir()
        with ZipFile(source) as archive:
            members = archive.infolist()
            if len(members) > 10_000 or sum(item.file_size for item in members) > artifacts.MAX_ARTIFACT_BYTES:
                raise BadZipFile("Pasta acima do limite de extração")
            for item in members:
                parts = item.filename.rstrip("/").split("/")
                if any(not part or part in (".", "..") or "\\" in part or ":" in part for part in parts):
                    raise BadZipFile("Caminho inválido na pasta")
                path = contents.joinpath(*parts[1:])
                if item.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                elif len(parts) > 1:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(item) as src, path.open("xb") as dest:
                        shutil.copyfileobj(src, dest)
                else:
                    raise BadZipFile("Estrutura inválida na pasta")
        try:
            contents.rename(target)
        except OSError:
            if not target.is_dir():
                raise
    return target


def pasta_materializada(source: Path) -> Path | None:
    if source.is_dir():
        return source
    cached = source.parent / ".folder-contents"
    return cached if source.is_file() and cached.is_dir() else None


def dentro_da_pasta(root: Path, relative: str) -> Path:
    if "\\" in relative or "\x00" in relative or any(part in (".", "..") for part in relative.split("/")) or relative.startswith("/"):
        raise FileNotFoundError(relative)
    target = root / relative
    if target.resolve() != target:
        raise FileNotFoundError(relative)
    return target


def adicionar_arvore(archive: ZipFile, root: Path, prefix: str, limit: int | None = None) -> None:
    archive.writestr(f"{prefix}/", b"")
    total = 0
    count = 1
    for path in root.rglob("*"):
        if path.is_symlink():
            continue
        if limit is not None:
            count += 1
            total += path.stat().st_size if path.is_file() else 0
            if count > 10_000 or total > limit:
                raise artifacts.ArtifactTooLarge("A pasta excede o limite por anexo.")
        name = f"{prefix}/{path.relative_to(root).as_posix()}"
        if path.is_dir():
            archive.writestr(f"{name}/", b"")
        elif path.is_file():
            archive.write(path, name)


def zip_da_pasta(root: Path, name: str, limit: int | None = None) -> tuple[TemporaryDirectory, Path]:
    temp = TemporaryDirectory(prefix="clocap-attachment-")
    output = Path(temp.name) / "folder.zip"
    try:
        with ZipFile(output, "w", compression=ZIP_STORED) as archive:
            adicionar_arvore(archive, root, artifacts.safe_filename(name), limit)
    except BaseException:
        temp.cleanup()
        raise
    return temp, output
