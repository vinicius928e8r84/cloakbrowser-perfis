from __future__ import annotations

import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import database as db
from .runtime import (
    data_dir_pinned_by_env,
    read_chosen_data_dir,
    standard_data_dir,
)

NETWORK_FILESYSTEMS = {"smbfs", "nfs", "afpfs", "webdav", "cifs", "smb3", "sshfs", "fuse.sshfs"}
SYNC_ATTRIBUTES = {
    "com.apple.icloud.desktop",
    "com.apple.fileprovider.fpfs#P",
    "com.apple.file-provider-domain-id",
}
CLOUD_FOLDERS_IN_HOME = (
    "dropbox",
    "google drive",
    "onedrive",
    "box",
    "box sync",
    "icloud drive",
    "pcloud drive",
)
EXPLANATIONS = {
    "icloud": "A pasta de dados está no iCloud Drive (ou na Mesa ou em Documentos sincronizados com ele).",
    "dropbox": "A pasta de dados está no Dropbox.",
    "nuvem": "A pasta de dados está numa pasta de aplicativo de nuvem.",
    "rede": "A pasta de dados está numa pasta de rede.",
}

moving = threading.Lock()
moved_to: Path | None = None


class PastaDeDadosError(ValueError):
    pass


class MoveError(PastaDeDadosError):
    pass


@dataclass(frozen=True)
class Forbidden:
    code: str
    message: str


def _text_of(code: str) -> Forbidden:
    return Forbidden(code, EXPLANATIONS[code])


def _normalized(path: Path | str) -> str:
    return str(path).replace("\\", "/")


def _synced_attributes(path: Path) -> set[str]:
    try:
        done = subprocess.run(
            ["xattr", str(path)], capture_output=True, text=True, timeout=3, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.strip() for line in done.stdout.splitlines() if line.strip()}


def _mounts() -> list[tuple[str, str]]:
    try:
        done = subprocess.run(["mount"], capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in done.stdout.splitlines():
        head, separator, tail = line.partition(" on ")
        if not separator or " (" not in tail:
            continue
        point, _, kind = tail.rpartition(" (")
        found.append((point, kind.split(",")[0].strip(") ")))
    return found


def _cloud_folder_name(name: str) -> bool:
    lowered = name.lower()
    return any(
        lowered == known or lowered.startswith(known + " ") for known in CLOUD_FOLDERS_IN_HOME
    )


def _by_text(text: str, home: Path | None) -> Forbidden | None:
    lowered = text.lower() + "/"
    if "/library/mobile documents/" in lowered:
        return _text_of("icloud")
    if "/library/cloudstorage/" in lowered:
        after = lowered.split("/library/cloudstorage/", 1)[1]
        return _text_of("dropbox" if after.startswith("dropbox") else "nuvem")
    if text.startswith("//"):
        return _text_of("rede")
    if home is not None:
        home_text = _normalized(home).rstrip("/").lower()
        if lowered.startswith(home_text + "/"):
            first = text[len(home_text) + 1:].split("/")[0]
            if first and _cloud_folder_name(first):
                return _text_of("dropbox" if first.lower().startswith("dropbox") else "nuvem")
    return None


def _by_attribute(
    path: Path,
    home: Path | None,
    attributes: Callable[[Path], set[str]],
) -> Forbidden | None:
    if home is None:
        return None
    home_text = _normalized(home).rstrip("/").lower()
    path_text = _normalized(path).lower()
    below = path_text[len(home_text) + 1:].split("/") if path_text.startswith(home_text + "/") else []
    if not below or below[0] == "library":
        return None
    for candidate in [path, *path.parents]:
        candidate_text = _normalized(candidate).lower()
        if candidate_text == home_text or not candidate_text.startswith(home_text + "/"):
            break
        if candidate.exists() and attributes(candidate) & SYNC_ATTRIBUTES:
            return _text_of("icloud")
    return None


def _by_mount(path: Path, mounts: Callable[[], list[tuple[str, str]]]) -> Forbidden | None:
    text = _normalized(path)
    best: tuple[int, str] | None = None
    for point, kind in mounts():
        if point != "/" and not (text == point or text.startswith(point.rstrip("/") + "/")):
            continue
        if best is None or len(point) >= best[0]:
            best = (len(point), kind)
    if best and best[1] in NETWORK_FILESYSTEMS:
        return _text_of("rede")
    return None


def classify(
    path: Path,
    host_os: str,
    home: Path | None = None,
    attributes: Callable[[Path], set[str]] = _synced_attributes,
    mounts: Callable[[], list[tuple[str, str]]] = _mounts,
) -> Forbidden | None:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    for candidate in (path, resolved):
        found = _by_text(_normalized(candidate), home)
        if found:
            return found
    if host_os == "macos":
        return _by_attribute(resolved, home, attributes) or _by_mount(resolved, mounts)
    return None


_cache: dict[str, Forbidden | None] = {}


def current_restriction(host_os: str, fresh: bool = False) -> Forbidden | None:
    key = f"{host_os}|{db.DATA_DIR}"
    if fresh or key not in _cache:
        _cache[key] = classify(Path(db.DATA_DIR), host_os, Path.home())
    return _cache[key]


def refusal_message(found: Forbidden) -> str:
    return (
        f"{found.message} Por isso o perfil não foi aberto. "
        "Em Configurações › Software › Armazenamento, abra \"Mover pasta\" e use \"Mover a pasta de dados\"."
    )


def moving_or_moved() -> bool:
    return moving.locked() or moved_to is not None


def check_data_folder(host_os: str) -> None:
    if moving.locked():
        raise PastaDeDadosError(
            "A pasta de dados está sendo movida, por isso o perfil não foi aberto. "
            "Tente de novo quando terminar."
        )
    if moved_to is not None:
        raise PastaDeDadosError(
            "A pasta de dados foi movida. Feche e abra o Manager de novo antes de abrir perfis."
        )
    found = current_restriction(host_os)
    if found:
        raise PastaDeDadosError(refusal_message(found))


def status(host_os: str) -> dict[str, Any]:
    in_use = Path(db.DATA_DIR)
    found = current_restriction(host_os, fresh=True)
    chosen = read_chosen_data_dir(host_os)
    pending = chosen if chosen is not None and chosen != in_use else None
    return {
        "path": str(in_use),
        "standard_path": str(standard_data_dir(host_os)),
        "blocked": found is not None,
        "reason": found.code if found else None,
        "message": found.message if found else None,
        "pinned_by_env": data_dir_pinned_by_env(),
        "next_path": str(pending) if pending else None,
        "moving": moving.locked(),
    }
