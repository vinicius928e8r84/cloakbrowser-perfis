from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request

from . import pastas_acesso, crm_identidade, acesso_perfis, crm_erros, subdivisoes_perfis, pasta_pessoal

from . import aquecimento_routes, artifacts, catalogo, catalogo_fluxo, catalogo_routes, contingencia, crm_routes
from . import lixeira, lote_routes
from . import extension_routes, extensions, pasta_de_dados_routes
from . import database as db
from . import compartilhamento_routes, emprestimo_routes, entrada_routes, liberacao_routes, subida_routes
from . import informacoes_usuario_routes, ip_de_origem
from . import ia_routes, listas_routes, servidor_routes, versao_routes
from cloakbrowser.license import CloakBrowserLicenseError

from . import profile_file_routes, saude_routes
from . import conexoes_shopify
from . import faturamento_routes, planos
from .profile_file_helpers import _not_archived
from .browser_instance import browser_mgr
from .browser_manager import (
    ProfileBusyError,
    SCREENSHOT_FILENAME,
    is_seat_limit_error,
    license_error_detail,
    test_proxy,
)
from .models import (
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

from . import ensino_shopify, fila_laboratorio, guia_shopify, processos_routes, sessao_agente

router = APIRouter()
router.include_router(processos_routes.router)
router.include_router(sessao_agente.router)
router.include_router(fila_laboratorio.router)
router.include_router(guia_shopify.router)
router.include_router(ensino_shopify.router)
router.include_router(saude_routes.router)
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
router.include_router(informacoes_usuario_routes.router)
router.include_router(profile_file_routes.router)
router.include_router(conexoes_shopify.router)
router.include_router(faturamento_routes.router)
router.include_router(crm_routes.router)


def _profile_response(profile: dict, extras: dict | None = None) -> ProfileResponse:
    extras = extras or catalogo.extras_de([profile])[profile["id"]]
    payload = {**profile, **browser_mgr.get_status(profile["id"]), **extras}
    payload["tags"] = [TagResponse(**tag) for tag in profile.get("tags", [])]
    return ProfileResponse(**payload)


@router.get("/api/profiles", response_model=list[ProfileResponse])
async def list_profiles(request: Request):
    perfis = pastas_acesso.visiveis(request, db.list_profiles())
    from .perfis_fixados import da_pessoa
    fixados = da_pessoa(crm_identidade.pessoa_atual(request))
    for perfil in perfis:
        perfil["fixado"] = fixados.get(perfil["id"])
    extras = catalogo.extras_de(perfis)
    return [_profile_response(profile, extras[profile["id"]]) for profile in perfis]


@router.get("/api/profiles/ip-direto")
async def ip_direto():
    return {"ip": await ip_de_origem.ip_publico()}


@router.post("/api/profiles/test-proxy", response_model=ProxyTestResponse)
async def test_proxy_endpoint(req: ProxyTestRequest):
    try:
        return await test_proxy(req.proxy)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/profiles/contingencia/{categoria}/nome")
async def sugerir_nome_contingencia(categoria: contingencia.Categoria):
    await catalogo_fluxo.antes_de_criar()
    return {"nome": db.sugerir_nome_contingencia(categoria)}


@router.post("/api/profiles", response_model=ProfileResponse, status_code=201)
async def create_profile(req: ProfileCreate, request: Request):
    return await criar_para_pessoa(req, request, crm_identidade.pessoa_atual(request))


async def criar_para_pessoa(req: ProfileCreate, request: Request, pessoa: dict):
    plano = planos.da_conta(pessoa)
    pessoal = not req.grupo
    with db.get_db() as conn, crm_erros.traduzindo():
        if plano == "essencial" and (req.modo_criacao != "manual" or req.extension_copy_from or req.extension_folders):
            raise crm_erros.Proibido("O plano Essencial permite apenas a criação manual de perfis.")
        if not acesso_perfis.e_admin(pessoa) and not (
            acesso_perfis.papel_de(pessoa) == "essencial" and pessoal
            or acesso_perfis.gerencia_grupo(conn, pessoa, req.grupo)
        ):
            raise crm_erros.Proibido("A sua conta não pode criar perfis nesta pasta.")
        if pessoal:
            if req.subdivisao:
                raise crm_erros.Invalido("Selecione um grupo para a subdivisão.")
        elif not acesso_perfis.e_admin(pessoa):
            pastas = acesso_perfis.pastas_da_pessoa(conn, pessoa["id"])
            if not acesso_perfis.permite_pasta(pastas, req.grupo, req.subdivisao):
                raise crm_erros.Proibido("Você não tem acesso a esta subdivisão.")
        if not pessoal:
            subdivisoes_perfis.obter_destino(conn, req.grupo, req.subdivisao)
    data = req.model_dump()
    data.pop("modo_criacao")
    if not pessoa.get("virtual"):
        data.update(autor_perfil=pessoa["id"], plano_perfil=plano)
    if pessoal:
        data["titular_pessoal"] = pessoa["id"]
    if not req.contingencia_categoria:
        data.pop("contingencia_categoria", None)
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
    if not req.contingencia_categoria and (refusal := _name_taken(req.name, pessoa)):
        raise refusal
    if not req.proxy:
        data["creator_ip"] = await ip_de_origem.ip_publico()
    with crm_erros.traduzindo():
        async with catalogo_fluxo.criando(data):
            if copy_from or folders:
                created = await extension_routes.create_with_extensions(data, copy_from, folders)
            else:
                created = db.create_profile(**data)
    return _profile_response(created)


@router.post("/api/profiles/reorder")
async def reorder_profiles(req: ReorderRequest, request: Request):
    pastas_acesso.conferir_edicao(request, req.ordered_ids)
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
    return await atualizar_para_pessoa(profile_id, req, crm_identidade.pessoa_atual(request))


async def atualizar_para_pessoa(profile_id: str, req: ProfileUpdate, pessoa: dict):
    current = db.get_profile(profile_id)
    if not current:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(current)
    data = req.model_dump(exclude_unset=True)
    if data.get("name") not in (None, current["name"]) and (
        refusal := _name_taken(data["name"], pessoa, profile_id)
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


@router.delete("/api/profiles/{profile_id}/trash")
async def excluir_da_lixeira(profile_id: str):
    await lixeira.apagar(profile_id)
    return {"ok": True}


@router.post("/api/profiles/{profile_id}/unarchive", response_model=ProfileResponse)
async def unarchive_profile(profile_id: str):
    if not db.get_profile(profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    async with catalogo_fluxo.com_trava(profile_id, enviar=False):
        unarchived = db.unarchive_profile(profile_id)
    if unarchived is None:
        raise HTTPException(404, "Perfil não encontrado.")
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
    pessoa = crm_identidade.pessoa_atual(request)
    plano = planos.da_conta(pessoa)
    with crm_erros.traduzindo():
        if plano == "essencial":
            raise crm_erros.Proibido("O plano Essencial permite apenas a criação manual de perfis.")
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)
    include_state = bool(req and req.include_browser_state)
    clone_id = db.new_profile_id()
    creator_ip = None if profile.get("proxy") else await ip_de_origem.ip_publico()

    if not include_state:
        with crm_erros.traduzindo():
            async with catalogo_fluxo.duplicando(profile_id, clone_id):
                profile = db.get_profile(profile_id)
                clone = db.duplicate_profile(profile_id, new_id=clone_id, creator_ip=creator_ip, autor_copia=pessoa["id"], plano_perfil=plano)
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
            clone = db.duplicate_profile(profile_id, new_id=clone_id, creator_ip=creator_ip, autor_copia=pessoa["id"], plano_perfil=plano)
    except crm_erros.Conflito as exc:
        shutil.rmtree(dst_dir, ignore_errors=True)
        raise HTTPException(409, str(exc)) from exc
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


@router.post("/api/profiles/{profile_id}/launch", response_model=LaunchResponse)
async def launch_profile(profile_id: str, request: Request, origem: Literal["painel", "api", "assumir"] = "api"):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    _not_archived(profile)
    assumir = origem == 'assumir'
    if not assumir and profile_id in browser_mgr.running:
        raise HTTPException(status_code=409, detail="Profile is already running")

    try:
        if assumir:
            anterior, pessoa = sessao_agente.obter(profile_id, request)
            async with anterior.controle.trava:
                anterior.controle.mudar('transferindo', pessoa)
                browser_mgr._transferindo.add(profile_id)
                try:
                    await browser_mgr.stop(profile_id, expected=anterior)
                    if anterior.context.pages:
                        raise HTTPException(409, 'O navegador do agente ainda não fechou.')
                    profile = db.get_profile(profile_id)
                    if not profile:
                        raise HTTPException(404, 'Perfil não encontrado.')
                    _not_archived(profile)
                    running = await browser_mgr.launch(profile, agente=False, manual=True)
                finally:
                    browser_mgr._transferindo.discard(profile_id)
        elif origem == 'api':
            running = await sessao_agente.abrir(profile)
        else:
            running = await browser_mgr.launch(profile, agente=False)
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
        cdp_url=None if assumir else f"/api/profiles/{profile_id}/cdp",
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
