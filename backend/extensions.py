from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import database as db

ENTRY_PREFIX = "extensions/"
_SMALL_PRIMES = (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73)
_RSA_OID = bytes.fromhex("06092a864886f70d0101010500")
_PUBLIC_EXPONENT = 65537


class ExtensionError(Exception):
    pass


@dataclass
class Extension:
    entry: str
    ext_id: str | None
    name: str
    version: str
    key_created: bool = False
    missing: bool = False


def profile_home(profile_id: str) -> Path:
    return Path(db.DATA_DIR) / "profile-home" / profile_id


def resolve_entry(profile_id: str, entry: str) -> Path:
    if not entry.startswith(ENTRY_PREFIX):
        return Path(entry)
    home = profile_home(profile_id)
    target = (home / entry).resolve()
    if home.resolve() not in target.parents:
        raise ExtensionError("Lugar de extensão inválido.")
    return target


def launch_paths(profile: dict[str, Any]) -> list[str]:
    return [
        str(resolve_entry(profile["id"], entry)) if entry.startswith(ENTRY_PREFIX) else entry
        for entry in profile.get("extension_paths") or []
    ]


def _der(tag: int, body: bytes) -> bytes:
    size = len(body)
    if size < 128:
        head = bytes([tag, size])
    else:
        raw = size.to_bytes((size.bit_length() + 7) // 8, "big")
        head = bytes([tag, 0x80 | len(raw)]) + raw
    return head + body


def _der_int(value: int) -> bytes:
    raw = value.to_bytes(value.bit_length() // 8 + 1, "big")
    return _der(0x02, raw)


def _is_probable_prime(n: int) -> bool:
    if any(n % p == 0 for p in _SMALL_PRIMES):
        return False
    d, shifts = n - 1, 0
    while d % 2 == 0:
        d //= 2
        shifts += 1
    for _ in range(12):
        x = pow(secrets.randbelow(n - 3) + 2, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(shifts - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _random_prime(bits: int) -> int:
    while True:
        candidate = secrets.randbits(bits) | (3 << (bits - 2)) | 1
        if candidate % _PUBLIC_EXPONENT != 1 and _is_probable_prime(candidate):
            return candidate


def new_key() -> str:
    modulus = _random_prime(1024) * _random_prime(1024)
    rsa_key = _der(0x30, _der_int(modulus) + _der_int(_PUBLIC_EXPONENT))
    spki = _der(0x30, _der(0x30, _RSA_OID) + _der(0x03, b"\x00" + rsa_key))
    return base64.b64encode(spki).decode("ascii")


def extension_id(key: str) -> str:
    try:
        der = base64.b64decode(key, validate=True)
    except ValueError as exc:
        raise ExtensionError("A chave (key) do manifest.json não é válida.") from exc
    digest = hashlib.sha256(der).hexdigest()[:32]
    return "".join(chr(ord("a") + int(char, 16)) for char in digest)


def read_manifest(folder: Path) -> dict[str, Any]:
    if not folder.is_dir():
        raise ExtensionError("Não encontrei esta pasta.")
    manifest_file = folder / "manifest.json"
    if not manifest_file.is_file():
        raise ExtensionError("Esta pasta não tem manifest.json. Escolha a pasta da extensão já descompactada.")
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ExtensionError("Não consegui ler o manifest.json desta pasta.") from exc
    if not isinstance(manifest, dict):
        raise ExtensionError("Não consegui ler o manifest.json desta pasta.")
    return manifest


def _display_name(folder: Path, manifest: dict[str, Any]) -> str:
    name = str(manifest.get("name") or folder.name)
    found = re.fullmatch(r"__MSG_(.+)__", name)
    if not found:
        return name
    locale = manifest.get("default_locale") or "en"
    try:
        messages = json.loads((folder / "_locales" / locale / "messages.json").read_text(encoding="utf-8-sig"))
        by_name = {key.lower(): value for key, value in messages.items()}
        return str(by_name[found.group(1).lower()]["message"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return folder.name


def describe_folder(folder: Path, entry: str) -> Extension:
    manifest = read_manifest(folder)
    key = manifest.get("key")
    return Extension(
        entry=entry,
        ext_id=extension_id(key) if isinstance(key, str) and key else None,
        name=_display_name(folder, manifest),
        version=str(manifest.get("version") or ""),
    )


def describe_entry(profile_id: str, entry: str) -> Extension:
    try:
        return describe_folder(resolve_entry(profile_id, entry), entry)
    except ExtensionError:
        return Extension(entry=entry, ext_id=None, name=Path(entry).name or entry, version="", missing=True)


def version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version))


def _copy_without_links(source: Path, target: Path) -> None:
    def skip_links(directory: str, names: list[str]) -> list[str]:
        return [name for name in names if (Path(directory) / name).is_symlink()]

    shutil.copytree(source, target, ignore=skip_links)


def _stage(profile_id: str, source: Path, key: str | None) -> tuple[Path, Extension]:
    manifest = read_manifest(source)
    existing = manifest.get("key")
    has_key = isinstance(existing, str) and bool(existing)
    final_key = existing if has_key else (key or new_key())
    created = not has_key
    ext_id = extension_id(final_key)
    staging = profile_home(profile_id) / "extensions" / f".novo-{uuid.uuid4().hex}"
    staging.parent.mkdir(parents=True, exist_ok=True)
    try:
        _copy_without_links(source, staging)
        if final_key != existing:
            manifest["key"] = final_key
            (staging / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    except OSError as exc:
        shutil.rmtree(staging, ignore_errors=True)
        raise ExtensionError("Não consegui copiar a pasta para dentro do perfil.") from exc
    info = describe_folder(staging, ENTRY_PREFIX + ext_id)
    info.key_created = created
    return staging, info


def _save_entries(profile: dict[str, Any], entries: list[str]) -> None:
    db.update_profile(profile["id"], extension_paths=entries)
    profile["extension_paths"] = entries


_KEYS_FILE = "extension-keys.json"
_keys_lock = threading.Lock()


def _keys_path() -> Path:
    return Path(db.DATA_DIR) / _KEYS_FILE


def _read_keys() -> dict[str, str]:
    try:
        keys = json.loads(_keys_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return keys if isinstance(keys, dict) else {}


def _write_keys(keys: dict[str, str]) -> None:
    destino = _keys_path()
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_name(destino.name + ".novo")
    try:
        provisorio.write_text(json.dumps(keys, indent=2), encoding="utf-8")
        os.replace(provisorio, destino)
    except OSError:
        provisorio.unlink(missing_ok=True)
        raise


def folder_key(source: Path) -> str | None:
    existing = read_manifest(source).get("key")
    if isinstance(existing, str) and existing:
        return None
    place = str(source.resolve())
    with _keys_lock:
        keys = _read_keys()
        if not isinstance(keys.get(place), str):
            keys[place] = new_key()
            try:
                _write_keys(keys)
            except OSError as exc:
                raise ExtensionError(
                    "Não consegui guardar a chave da extensão na pasta de dados. "
                    "Veja se o disco tem espaço e se a pasta permite gravar."
                ) from exc
        return keys[place]


def _keys_by_name(profile: dict[str, Any], inside_only: bool = False) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for entry in profile.get("extension_paths") or []:
        if inside_only and not entry.startswith(ENTRY_PREFIX):
            continue
        try:
            folder = resolve_entry(profile["id"], entry)
            manifest = read_manifest(folder)
        except ExtensionError:
            continue
        key = manifest.get("key")
        name = _display_name(folder, manifest)
        if isinstance(key, str) and key:
            found[name] = found.get(name) or key
        else:
            found.setdefault(name, None)
    return found


def _key_without_manifest_key(profile: dict[str, Any], source: Path) -> str | None:
    manifest = read_manifest(source)
    if isinstance(manifest.get("key"), str) and manifest["key"]:
        return None
    name = _display_name(source, manifest)
    if name in _keys_by_name(profile, inside_only=True):
        raise ExtensionError(f"{name} já está neste perfil. Use Atualizar para trocar a pasta.")
    for other in db.list_profiles():
        key = _keys_by_name(other).get(name)
        if key:
            return key
    return folder_key(source)


def add(profile: dict[str, Any], folder: str) -> Extension:
    source = Path(folder).expanduser()
    staging, info = _stage(profile["id"], source, _key_without_manifest_key(profile, source))
    target = resolve_entry(profile["id"], info.entry)
    if target.exists():
        shutil.rmtree(staging, ignore_errors=True)
        raise ExtensionError(f"{info.name} já está neste perfil. Use Atualizar para trocar a pasta.")
    staging.rename(target)
    entries = list(profile.get("extension_paths") or [])
    _save_entries(profile, [*entries, info.entry])
    return info


def bring_inside(profile: dict[str, Any], entry: str) -> Extension:
    source = Path(entry).expanduser()
    staging, info = _stage(profile["id"], source, folder_key(source))
    target = resolve_entry(profile["id"], info.entry)
    if target.exists():
        shutil.rmtree(staging, ignore_errors=True)
    else:
        staging.rename(target)
    entries: list[str] = []
    for item in profile.get("extension_paths") or []:
        item = info.entry if item == entry else item
        if item not in entries:
            entries.append(item)
    _save_entries(profile, entries)
    return info


def update(profile: dict[str, Any], entry: str, folder: str) -> Extension:
    if entry not in (profile.get("extension_paths") or []) or not entry.startswith(ENTRY_PREFIX):
        raise ExtensionError("Esta extensão não está dentro do perfil.")
    current = describe_entry(profile["id"], entry)
    source = Path(folder).expanduser()
    incoming = describe_folder(source, entry)
    if incoming.ext_id is None and incoming.name == current.name:
        key = read_manifest(resolve_entry(profile["id"], entry)).get("key")
    elif incoming.ext_id == entry[len(ENTRY_PREFIX):]:
        key = None
    else:
        raise ExtensionError(f"Esta pasta é do {incoming.name}, não do {current.name}.")
    staging, info = _stage(profile["id"], source, key)
    target = resolve_entry(profile["id"], entry)
    retired = target.with_name(f".velho-{uuid.uuid4().hex}")
    if target.exists():
        target.rename(retired)
    staging.rename(target)
    shutil.rmtree(retired, ignore_errors=True)
    info.key_created = False
    return info


def remove(profile: dict[str, Any], entry: str) -> None:
    entries = list(profile.get("extension_paths") or [])
    if entry not in entries:
        raise ExtensionError("Esta extensão não está neste perfil.")
    if entry.startswith(ENTRY_PREFIX):
        shutil.rmtree(resolve_entry(profile["id"], entry), ignore_errors=True)
    _save_entries(profile, [item for item in entries if item != entry])


def copy_to(source: dict[str, Any], entry: str, target: dict[str, Any]) -> str:
    if not entry.startswith(ENTRY_PREFIX) or entry not in (source.get("extension_paths") or []):
        raise ExtensionError("Esta extensão não está dentro do perfil.")
    if entry in (target.get("extension_paths") or []):
        return "ja_tinha"
    origin = resolve_entry(source["id"], entry)
    if not origin.is_dir():
        raise ExtensionError("A pasta desta extensão ainda não está neste Mac. Abra o perfil de origem uma vez.")
    destination = resolve_entry(target["id"], entry)
    destination.parent.mkdir(parents=True, exist_ok=True)
    _copy_without_links(origin, destination)
    _save_entries(target, [*(target.get("extension_paths") or []), entry])
    return "copiada"


def copy_all(source: dict[str, Any], target: dict[str, Any]) -> None:
    entries = list(source.get("extension_paths") or [])
    for entry in entries:
        destination = resolve_entry(target["id"], entry)
        if entry.startswith(ENTRY_PREFIX) and not destination.exists():
            origin = resolve_entry(source["id"], entry)
            if origin.is_dir():
                destination.parent.mkdir(parents=True, exist_ok=True)
                _copy_without_links(origin, destination)
    _save_entries(target, entries)


def _newer(version: str, others: list[str]) -> str | None:
    best = max(others, key=version_tuple, default=None)
    if best is not None and version_tuple(best) > version_tuple(version):
        return best
    return None


def list_for(profile: dict[str, Any], everyone: list[dict[str, Any]]) -> list[dict[str, Any]]:
    others = [
        (other["name"], [describe_entry(other["id"], e) for e in other.get("extension_paths") or []])
        for other in everyone
        if other["id"] != profile["id"]
    ]
    items = []
    for entry in profile.get("extension_paths") or []:
        info = describe_entry(profile["id"], entry)
        same = [(name, i) for name, infos in others for i in infos if info.ext_id and i.ext_id == info.ext_id]
        items.append({
            "entry": entry,
            "ext_id": info.ext_id,
            "name": info.name,
            "version": info.version,
            "missing": info.missing,
            "managed": entry.startswith(ENTRY_PREFIX),
            "also_in": sorted({name for name, _ in same}),
            "newer_elsewhere": _newer(info.version, [i.version for _, i in same]),
        })
    return items
