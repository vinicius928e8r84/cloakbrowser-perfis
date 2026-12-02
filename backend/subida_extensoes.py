from __future__ import annotations

from pathlib import Path

from . import extensions


def _lista(itens: list[str]) -> str:
    return ", ".join(itens)


def copiar_para_dentro(perfil: dict) -> list[str]:
    recomecam: list[str] = []
    sumiram: list[str] = []
    falharam: list[str] = []
    for entrada in list(perfil.get("extension_paths") or []):
        if entrada.startswith(extensions.ENTRY_PREFIX):
            continue
        if not Path(entrada).expanduser().is_dir():
            sumiram.append(entrada)
            continue
        try:
            info = extensions.bring_inside(perfil, entrada)
        except extensions.ExtensionError:
            falharam.append(entrada)
            continue
        if info.key_created:
            recomecam.append(info.name)
    nome = perfil["name"]
    avisos = []
    if recomecam:
        avisos.append(
            f"{nome}: estas extensões não tinham chave própria e recomeçam do zero "
            f"depois de copiadas para dentro do perfil: {_lista(recomecam)}."
        )
    if sumiram:
        avisos.append(
            f"{nome}: estas pastas de extensão não existem mais neste Mac e ficaram sem cópia: {_lista(sumiram)}."
        )
    if falharam:
        avisos.append(f"{nome}: não consegui copiar estas pastas de extensão para dentro do perfil: {_lista(falharam)}.")
    return avisos
