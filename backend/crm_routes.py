from __future__ import annotations

from fastapi import APIRouter

from . import (
    amigos,
    cloud_api, cloud_acoes, cloud_arquivos, cloud_cadastro, perfis_fixados,
    cloud_grupos,
    cloud_compartilhamento,
    cloud_perfis,
    cloud_exclusoes,
    crm_gestao_routes,
    convites_hierarquia,
    grupos_painel,
    crm_metas_routes,
    crm_notificacoes_routes,
    crm_sessao_routes,
    crm_tarefas_routes,
)

router = APIRouter()
router.include_router(amigos.router)
router.include_router(cloud_api.router)
router.include_router(cloud_grupos.router)
router.include_router(cloud_compartilhamento.router)
router.include_router(cloud_acoes.router)
router.include_router(cloud_cadastro.router)
router.include_router(cloud_arquivos.router)
router.include_router(perfis_fixados.router)
router.include_router(cloud_perfis.router)
router.include_router(cloud_exclusoes.router)
router.include_router(crm_sessao_routes.router)
router.include_router(crm_gestao_routes.router)
router.include_router(convites_hierarquia.router)
router.include_router(grupos_painel.router)
router.include_router(crm_tarefas_routes.router)
router.include_router(crm_metas_routes.router)
router.include_router(crm_notificacoes_routes.router)
