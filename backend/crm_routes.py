from __future__ import annotations

from fastapi import APIRouter

from . import (
    crm_gestao_routes,
    crm_metas_routes,
    crm_notificacoes_routes,
    crm_sessao_routes,
    crm_tarefas_routes,
)

router = APIRouter()
router.include_router(crm_sessao_routes.router)
router.include_router(crm_gestao_routes.router)
router.include_router(crm_tarefas_routes.router)
router.include_router(crm_metas_routes.router)
router.include_router(crm_notificacoes_routes.router)
