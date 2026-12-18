from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import crm_identidade, database, gastos_de_api
from .branding_geracao import gerar_png
from .informacoes_usuario_routes import conta_local

router = APIRouter(prefix="/api/profiles/{profile_id}/branding-images")
MAX_UPLOAD = 12 * 1024 * 1024
Modo = Literal["auto", "manual"]
Imagens = Literal[
    "logo", "logo-horizontal", "icone", "logo-preto", "logo-branco",
    "hero-desktop", "colecao", "faixa", "hero-mobile",
]
BANNERS = ("hero-desktop", "colecao", "faixa", "hero-mobile")
VARIANTES = {
    "logo": ("1024x1024", ""),
    "logo-horizontal": ("1536x1024", "Use a horizontal lockup, with the icon beside the wordmark."),
    "icone": ("1024x1024", "Use only the icon. No text or wordmark."),
    "logo-preto": ("1024x1024", "Use only a black icon and wordmark on a solid white background."),
    "logo-branco": ("1024x1024", "Use only a white icon and wordmark on a solid black background."),
}
TIPOS = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


class IdentidadeVisual(BaseModel):
    brand: str = Field(min_length=1, max_length=250)
    niche: str = Field(min_length=1, max_length=250)
    subniche: str = Field(default="", max_length=250)
    categories: str = Field(default="", max_length=2000)
    audience: str = Field(default="", max_length=1000)
    logo_brief: str = Field(default="", max_length=4000)
    primary: str = Field(default="", max_length=7)
    secondary: str = Field(default="", max_length=7)
    accent: str = Field(default="", max_length=7)
    background: str = Field(default="", max_length=7)
    text: str = Field(default="", max_length=7)


def _pasta(profile_id: UUID, request: Request) -> Path:
    conta_local(str(profile_id), request)
    return database.DATA_DIR / "branding" / str(profile_id)


def _extensao(dados: bytes) -> str:
    if dados.startswith(b"\x89PNG\r\n\x1a\n") and dados[12:16] == b"IHDR":
        return "png"
    if dados.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if dados.startswith(b"RIFF") and dados[8:12] == b"WEBP":
        return "webp"
    raise HTTPException(415, "Escolha uma imagem PNG, JPEG ou WebP.")


def _salvar(pasta: Path, imagem: Imagens, modo: Modo, dados: bytes) -> dict[str, str]:
    extensao = _extensao(dados)
    destino = pasta / imagem / modo
    destino.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destino) as temporaria:
        arquivo = Path(temporaria) / "imagem"
        arquivo.write_bytes(dados)
        os.replace(arquivo, destino / "imagem")
    return {"versao": str((destino / "imagem").stat().st_mtime_ns), "tipo": TIPOS[extensao]}


def _prompts(dados: IdentidadeVisual) -> tuple[str, list[str]]:
    script = Path.home() / ".agents/skills/criar-loja-payments/scripts/gerar_prompts_visuais.py"
    python = shutil.which("python3") if getattr(sys, "frozen", False) else sys.executable
    if not script.is_file() or not python:
        raise HTTPException(409, "O gerador de prompts da skill Criar Loja Payments não está disponível.")
    marca = {
        "nome": dados.brand.strip(),
        "subnicho": dados.subniche.strip() or dados.niche.strip(),
        "publico": dados.audience,
        "o_que_vende": [item.strip() for item in re.split(r"[,\n]", dados.categories) if item.strip()],
        "logo_briefing": dados.logo_brief,
        "paleta": dict(zip(
            ("primaria", "secundaria", "destaque", "fundo", "texto"),
            (dados.primary, dados.secondary, dados.accent, dados.background, dados.text),
        )),
    }
    try:
        with TemporaryDirectory(prefix="multilogin-prompts-") as diretorio:
            raiz = Path(diretorio)
            origem = raiz / "marca.json"
            origem.write_text(json.dumps(marca, ensure_ascii=False), encoding="utf-8")
            subprocess.run(
                [python, "-I", str(script), str(origem), str(raiz)],
                capture_output=True, check=True, timeout=15,
            )
            logo, = re.findall(r"^\x60\x60\x60\n(.*?)\n\x60\x60\x60$", (raiz / "prompt-logo.md").read_text(), re.M | re.S)
            banners = re.findall(r"^\x60\x60\x60\n(.*?)\n\x60\x60\x60$", (raiz / "prompts-banners.md").read_text(), re.M | re.S)
            if len(banners) != len(BANNERS):
                raise ValueError
    except (OSError, ValueError, subprocess.SubprocessError):
        raise HTTPException(502, "Não consegui gerar os prompts com a skill de logo e banners.") from None
    return logo, banners


@router.get("/{imagem}/{modo}")
def imagem_salva(profile_id: UUID, imagem: Imagens, modo: Modo, request: Request):
    arquivo = _pasta(profile_id, request) / imagem / modo / "imagem"
    if not arquivo.is_file():
        raise HTTPException(404, "Imagem ainda não cadastrada.")
    with arquivo.open("rb") as fonte:
        extensao = _extensao(fonte.read(16))
    return FileResponse(arquivo, media_type=TIPOS[extensao], filename=f'{imagem}.{extensao}', content_disposition_type='inline', headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.get("")
def listar_imagens(profile_id: UUID, request: Request):
    pasta = _pasta(profile_id, request)
    resultado = {}
    for imagem in (*VARIANTES, *BANNERS):
        for modo in ("auto", "manual"):
            arquivo = pasta / imagem / modo / "imagem"
            if arquivo.is_file():
                resultado.setdefault(imagem, {})[modo] = str(arquivo.stat().st_mtime_ns)
    return resultado


@router.put("/{imagem}/manual")
async def enviar_imagem(profile_id: UUID, imagem: Imagens, request: Request):
    pasta = _pasta(profile_id, request)
    dados = bytearray()
    async for bloco in request.stream():
        if len(dados) + len(bloco) > MAX_UPLOAD:
            raise HTTPException(413, "A imagem deve ter até 12 MB.")
        dados.extend(bloco)
    return _salvar(pasta, imagem, "manual", bytes(dados))


@router.post("/{imagem}/auto")
def gerar_imagem_branding(profile_id: UUID, imagem: Imagens, pedido: IdentidadeVisual, request: Request):
    pasta = _pasta(profile_id, request)
    if not pedido.brand.strip() or not pedido.niche.strip():
        raise HTTPException(400, "Defina o nome da marca e o nicho para gerar a imagem.")
    logo, banners = _prompts(pedido)
    if imagem in VARIANTES:
        tamanho, variacao = VARIANTES[imagem]
        prompt = f"{logo}\nAdapt the aspect ratio to {tamanho}. {variacao}\nDesign brief: {pedido.logo_brief}"
    else:
        tamanho = "1024x1536" if imagem == "hero-mobile" else "1536x1024"
        prompt = banners[BANNERS.index(imagem)]
    with gastos_de_api.da_conta(crm_identidade.pessoa_atual(request)["id"]):
        dados, _ = gerar_png(prompt, tamanho)
    return _salvar(pasta, imagem, "auto", dados)
