from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from . import database as db
from . import atualizacao, mover_pasta, pasta_de_dados
from .browser_instance import browser_mgr
from .runtime import data_dir_pinned_by_env, standard_data_dir

logger = logging.getLogger("cloakbrowser.manager")

router = APIRouter()


class MoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination: str | None = None


@router.get("/api/data-folder")
async def get_data_folder():
    return pasta_de_dados.status(browser_mgr.runtime.host_os)


@router.post("/api/data-folder/move")
async def move_data_folder(payload: MoveRequest):
    host_os = browser_mgr.runtime.host_os
    if data_dir_pinned_by_env():
        raise HTTPException(
            status_code=409,
            detail=(
                "A pasta de dados está fixada por uma variável de ambiente, que vale mais que esta tela. "
                "Tire a variável CLOAKBROWSER_MANAGER_DATA_DIR e abra o Manager de novo."
            ),
        )
    if browser_mgr.running or browser_mgr._launching:
        raise HTTPException(
            status_code=409,
            detail="Feche todos os perfis antes de mover a pasta de dados.",
        )
    motivo = await asyncio.to_thread(atualizacao.motivo_de_espera)
    if motivo:
        raise HTTPException(
            status_code=409,
            detail=f"A pasta de dados não foi movida porque {motivo}. Tente de novo quando terminar.",
        )
    chosen = payload.destination.strip() if payload.destination else ""
    destination = Path(chosen).expanduser() if chosen else standard_data_dir(host_os)
    try:
        result = await asyncio.to_thread(mover_pasta.move, Path(db.DATA_DIR), destination, host_os)
    except pasta_de_dados.PastaDeDadosError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        logger.error("Failed to move data folder: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Não consegui mover a pasta de dados.")
    logger.info("Data folder copied to %s (%d files)", result["to_path"], result["files"])
    return result
