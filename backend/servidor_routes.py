from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from . import database as db
from . import chaveiro, crm_identidade, rede_privada, servidor_config
from .mac_settings import mac_name
from .pasta_servidor import (
    PastaServidor,
    PerfilInvalido,
    SemRestic,
    SemVersao,
    SeparadaNaoEncontrada,
    Trava,
    TravaDeOutroMac,
    TravaMudou,
    TravaOcupada,
)
from .servidor_restic import ErroRestic, Restic, localizar_restic
from .servidor_transporte import ErroDeTransporte, TransporteSftp
from .settings_store import load_settings, save_settings

router = APIRouter()

SEM_SERVIDOR = "Preencha o endereço do servidor e a conta de arquivos em Configurações › Software › Compartilhamento › Tailscale."
SEM_SENHA = "Este Mac ainda não tem a senha do restic. Ela é criada na entrada no compartilhamento."
FORA_DO_ALCANCE = (
    "Não consegui falar com o servidor, então nada foi feito. "
    "Confira se a rede privada está ligada e tente de novo."
)


class ServidorConfig(BaseModel):
    endereco: str
    conta: str


class ServidorConfigUpdate(BaseModel):
    endereco: str | None = None
    conta: str | None = None


def ler_status_da_rede() -> dict | None:
    return rede_privada.ler_status_do_tailscale()


def nome_deste_mac() -> str:
    return mac_name(load_settings())


def obter_senha_restic() -> str | None:
    try:
        return chaveiro.ler_senha()
    except chaveiro.SemChaveiro:
        return None


def criar_pasta_servidor() -> PastaServidor:
    guardado = load_settings()
    if not servidor_config.completa(guardado):
        raise HTTPException(status_code=409, detail=SEM_SERVIDOR)
    atual = servidor_config.ler(guardado)
    transporte = TransporteSftp(
        atual["endereco"], atual["conta"], servidor_config.arquivo_known_hosts()
    )
    senha = obter_senha_restic()
    if senha is None:
        return PastaServidor(transporte, None)
    cache = servidor_config.pasta_do_servidor() / "cache-restic"
    return PastaServidor(transporte, Restic(localizar_restic(), senha, transporte.opcoes_restic(), cache))


def _quando(trava: Trava) -> str:
    try:
        return datetime.fromisoformat(trava.desde).astimezone().strftime("%d/%m às %H:%M")
    except ValueError:
        return "um momento que não sei dizer"


def _traduzir(erro: Exception) -> HTTPException:
    if isinstance(erro, TravaOcupada):
        quando = _quando(erro.trava)
        return HTTPException(409, f"Este perfil está em uso por {erro.trava.mac}, desde {quando}.")
    if isinstance(erro, TravaDeOutroMac):
        return HTTPException(409, f"A trava deste perfil é de {erro.trava.mac}, não deste Mac.")
    if isinstance(erro, TravaMudou):
        return HTTPException(409, "A trava deste perfil mudou enquanto você decidia. Olhe de novo antes de forçar a liberação.")
    if isinstance(erro, SeparadaNaoEncontrada):
        return HTTPException(404, str(erro))
    if isinstance(erro, SemRestic):
        return HTTPException(409, SEM_SENHA)
    if isinstance(erro, SemVersao):
        return HTTPException(404, str(erro))
    if isinstance(erro, PerfilInvalido):
        return HTTPException(400, str(erro))
    if isinstance(erro, ErroDeTransporte):
        return HTTPException(502, FORA_DO_ALCANCE)
    if isinstance(erro, ErroRestic):
        return HTTPException(502, str(erro))
    raise erro


async def _na_pasta_do_servidor(funcao):
    try:
        return await asyncio.to_thread(lambda: funcao(criar_pasta_servidor()))
    except HTTPException:
        raise
    except Exception as erro:
        raise _traduzir(erro) from erro


def exigir_gestao_tailscale(request: Request) -> None:
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get("virtual") and not crm_identidade.exige_login():
        return
    if pessoa.get("virtual") or pessoa["papel"] != "fundador":
        raise HTTPException(403, "A configuração do Tailscale é exclusiva do Admin.")


@router.get("/api/servidor", response_model=ServidorConfig, dependencies=[Depends(exigir_gestao_tailscale)])
async def ler_configuracao():
    return servidor_config.ler(load_settings())


@router.put("/api/servidor", response_model=ServidorConfig, dependencies=[Depends(exigir_gestao_tailscale)])
async def gravar_configuracao(pedido: ServidorConfigUpdate):
    guardado = load_settings()
    try:
        servidor_config.gravar(guardado, pedido.endereco, pedido.conta)
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro
    save_settings(guardado)
    return servidor_config.ler(guardado)


def _testar(pasta: PastaServidor, status: dict | None, endereco: str) -> str:
    if not rede_privada.na_rede(status):
        return rede_privada.FORA_DA_REDE
    par = rede_privada.achar_servidor(status, endereco)
    if not rede_privada.servidor_responde(par):
        return rede_privada.SERVIDOR_SEM_RESPOSTA
    linhas = rede_privada.linhas_do_known_hosts(par, endereco)
    rede_privada.gravar_known_hosts(servidor_config.arquivo_known_hosts(), linhas)
    try:
        pasta.testar()
    except ErroDeTransporte:
        return rede_privada.SERVIDOR_SEM_RESPOSTA
    return rede_privada.TUDO_CERTO


@router.post("/api/servidor/testar-conexao", dependencies=[Depends(exigir_gestao_tailscale)])
async def testar_conexao():
    endereco = servidor_config.ler(load_settings())["endereco"]
    status = await asyncio.to_thread(ler_status_da_rede)
    estado = await _na_pasta_do_servidor(lambda pasta: _testar(pasta, status, endereco))
    return {"estado": estado, "mensagem": rede_privada.MENSAGENS[estado]}


@router.get("/api/servidor/perfis/{perfil_id}/trava")
async def ler_trava(perfil_id: str):
    trava = await _na_pasta_do_servidor(lambda pasta: pasta.ler_trava(perfil_id))
    return {"trava": None if trava is None else {"mac": trava.mac, "desde": trava.desde}}


@router.post("/api/servidor/perfis/{perfil_id}/trava")
async def pegar_trava(perfil_id: str):
    mac = nome_deste_mac()
    trava = await _na_pasta_do_servidor(lambda pasta: pasta.pegar_trava(perfil_id, mac))
    return {"mac": trava.mac, "desde": trava.desde}


@router.delete("/api/servidor/perfis/{perfil_id}/trava")
async def soltar_trava(perfil_id: str):
    mac = nome_deste_mac()
    await _na_pasta_do_servidor(lambda pasta: pasta.soltar_trava(perfil_id, mac))
    return {"ok": True}


@router.post("/api/servidor/perfis/{perfil_id}/versoes")
async def enviar_versao(perfil_id: str):
    perfil = db.get_profile(perfil_id)
    if not perfil:
        raise HTTPException(404, "Perfil não encontrado.")
    mac = nome_deste_mac()
    versao = await _na_pasta_do_servidor(
        lambda pasta: pasta.enviar_versao(perfil_id, Path(perfil["user_data_dir"]), mac)
    )
    return {"versao": versao}


@router.get("/api/servidor/perfis/{perfil_id}/versoes")
async def listar_versoes(perfil_id: str):
    versoes = await _na_pasta_do_servidor(lambda pasta: pasta.versoes(perfil_id))
    return {"versoes": [{"versao": v["versao"], "quando": v["quando"]} for v in versoes]}


@router.post("/api/servidor/perfis/{perfil_id}/baixar")
async def baixar_versao(perfil_id: str):
    destino = servidor_config.pasta_do_servidor() / "baixados" / perfil_id
    baixada = await _na_pasta_do_servidor(lambda pasta: pasta.baixar_versao(perfil_id, destino))
    return {"versao": baixada["versao"], "pasta": str(baixada["pasta"])}
