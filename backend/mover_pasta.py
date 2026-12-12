from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import pasta_de_dados
from .pasta_de_dados import MoveError, classify, moving
from .runtime import POINTER_FILE, write_chosen_data_dir

SKIPPED_AT_TOP = {POINTER_FILE, "profiles.db-shm", "logs"}
HASHED_AT_TOP_PREFIXES = ("profiles.db", "settings.json")


def _walk(root: Path) -> Iterator[tuple[Path, Path]]:
    if not root.is_dir():
        return
    for folder, dirs, files in os.walk(root):
        base = Path(folder)
        for name in [*dirs, *files]:
            full = base / name
            relative = full.relative_to(root)
            if relative.parts[0] in SKIPPED_AT_TOP:
                continue
            yield relative, full


def _digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def _copy_all(origin: Path, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    copied = 0
    for relative, source in _walk(origin):
        target = destination / relative
        if source.is_symlink():
            os.symlink(os.readlink(source), target)
        elif source.is_dir():
            target.mkdir(exist_ok=True)
        else:
            shutil.copy2(source, target)
            copied += 1
    return copied


def _missing(origin: Path, destination: Path) -> list[str]:
    problems = []
    for relative, source in _walk(origin):
        target = destination / relative
        if not os.path.lexists(target):
            problems.append(relative.as_posix())
        elif source.is_file() and not source.is_symlink():
            if source.stat().st_size != target.stat().st_size:
                problems.append(f"{relative.as_posix()} (tamanho diferente)")
            elif len(relative.parts) == 1 and relative.name.startswith(HASHED_AT_TOP_PREFIXES):
                if _digest(source) != _digest(target):
                    problems.append(f"{relative.as_posix()} (conteúdo diferente)")
    return problems


def _counts(conn: sqlite3.Connection) -> dict[str, int]:
    names = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    return {name: conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in names}


def _repoint_profiles(database: Path, origins: tuple[Path, ...], destination: Path) -> None:
    if not database.is_file():
        return
    conn = sqlite3.connect(str(database))
    try:
        before = _counts(conn)
        if "profiles" in before:
            with conn:
                for profile_id, folder in conn.execute("SELECT id, user_data_dir FROM profiles").fetchall():
                    inside = next(
                        (Path(folder).relative_to(o) for o in origins if _inside(Path(folder), o)),
                        None,
                    )
                    if inside is None:
                        continue
                    conn.execute(
                        "UPDATE profiles SET user_data_dir = ? WHERE id = ?",
                        (str(destination / inside), profile_id),
                    )
        if _counts(conn) != before:
            raise MoveError("A conferência do banco falhou: o número de linhas mudou na cópia.")
    finally:
        conn.close()


def _inside(inner: Path, outer: Path) -> bool:
    try:
        inner.relative_to(outer)
    except ValueError:
        return False
    return True


def check_destination(origin: Path, destination: Path, host_os: str) -> Path:
    if not destination.is_absolute():
        raise MoveError("Escreva o caminho completo da pasta, começando pela raiz.")
    destination = destination.resolve()
    origin = origin.resolve()
    if destination == origin:
        raise MoveError("A pasta escolhida é a que já está em uso.")
    if _inside(destination, origin) or _inside(origin, destination):
        raise MoveError("A pasta escolhida não pode ficar dentro da pasta atual, nem conter ela.")
    found = classify(destination, host_os, Path.home())
    if found:
        raise MoveError(f"{found.message} Escolha uma pasta que não seja de nuvem nem de rede.")
    if destination.exists():
        if not destination.is_dir():
            raise MoveError("A pasta escolhida é um arquivo, não uma pasta.")
        if [entry for entry in destination.iterdir() if entry.name != POINTER_FILE]:
            raise MoveError(
                "A pasta escolhida já tem arquivos. Escolha uma pasta vazia ou nova: "
                "não mexi em nada."
            )
    return destination


def move(origin: Path, destination: Path, host_os: str) -> dict[str, Any]:
    if not moving.acquire(blocking=False):
        raise MoveError("Já estou movendo a pasta de dados. Espere terminar.")
    try:
        destination = check_destination(origin, destination, host_os)
        origins = (origin, origin.resolve())
        origin = origins[1]
        try:
            copied = _copy_all(origin, destination)
        except OSError as exc:
            raise MoveError(
                f"Não consegui copiar tudo para a pasta nova ({exc.strerror or exc}). "
                f"A pasta antiga não foi mexida e o Manager continua usando ela. O que ficou em {destination} "
                "pode ser apagado à mão, ou escolha outra pasta."
            ) from exc
        problems = _missing(origin, destination)
        if problems:
            shown = ", ".join(problems[:5])
            raise MoveError(
                f"A conferência achou {len(problems)} item(ns) faltando ou diferentes na cópia: {shown}. "
                "Nada foi trocado: o Manager continua usando a pasta antiga."
            )
        _repoint_profiles(destination / "profiles.db", origins, destination)
        write_chosen_data_dir(host_os, destination)
        pasta_de_dados.moved_to = destination
        return {
            "from_path": str(origin),
            "to_path": str(destination),
            "files": copied,
            "needs_restart": True,
            "message": (
                f"Pronto: copiei e conferi {copied} arquivos em {destination}. "
                f"A pasta antiga continua intacta em {origin}; se ela está na nuvem, os perfis "
                "continuam lá até você apagá-la à mão, quando quiser. "
                "Feche e abra o Manager de novo para passar a usar a pasta nova."
            ),
        }
    finally:
        moving.release()
