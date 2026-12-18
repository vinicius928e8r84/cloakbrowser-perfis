from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from html import escape
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from . import loja_campos_politicas, loja_controle, loja_politicas
from .loja_infoprodutos import ErroLoja, Plano, gravar, gravar_json
from .loja_tema_info import pacote_vitrine

__all__ = ['carregar_limpador', 'compactar', 'ferramenta', 'materiais', 'navegador', 'pacote_vitrine', 'pdfs', 'politicas']


def ferramenta(nome: str) -> Path:
    skill = Path(os.environ.get("CLOAKBROWSER_LOJA_SKILL", Path.home() / ".agents/skills/criar-loja-payments"))
    return skill / "scripts" / nome


def carregar_limpador():
    script = ferramenta("imagens/nucleo.py")
    spec = spec_from_file_location("limpeza_de_arquivos_loja", script)
    if not script.is_file() or not spec or not spec.loader:
        raise ErroLoja("Instale a skill criar-loja-payments para preparar as imagens e os PDFs.")
    modulo = module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.limpar


def navegador() -> str:
    candidatos = (
        os.environ.get("CLOAKBROWSER_LOJA_CHROME"),
        shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    )
    executavel = next((p for p in candidatos if p and Path(p).is_file()), None)
    if not executavel:
        raise ErroLoja("A geração de PDF precisa do Chrome, Brave ou Chromium instalado.")
    return executavel


def _texto(texto: str) -> str:
    return escape(texto).replace("{", "&#123;").replace("}", "&#125;")


def _paragrafos(textos: list[str]) -> str:
    return "".join(f"<p>{_texto(texto)}</p>" for texto in textos)


def _cores(plano: Plano) -> str:
    m = plano.marca
    return f":root{{--ink:{m.text_color};--page:{m.background_color};--primary:{m.primary_color};--accent:{m.accent_color}}}"


CSS_PDF = """
@page{size:A4;margin:18mm 20mm}
@page:first{margin:0}
*{box-sizing:border-box}
body{color:#242428;font:11pt/1.48 Georgia,serif;margin:0}
h1,h2,h3{color:#181820;font-family:Arial,sans-serif;line-height:1.13;break-after:avoid}
h1{font-size:33pt}h2{font-size:23pt}h3{font-size:12pt}
.cover{width:210mm;height:297mm;background:var(--primary);break-after:page;display:grid;place-items:center}
.cover img{width:100%;height:100%;object-fit:contain}
article, .part{break-before:page}
.kicker{font:700 10pt Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase}
.box{border-left:2mm solid var(--accent);background:#f4f4f4;padding:3mm 5mm;margin-top:3mm;break-inside:avoid}
.box h3{margin:0 0 2mm}.box ul,.box p{margin:0}.box li{margin:1mm 0}
p{orphans:3;widows:3}
"""


def _capitulos(capitulos: list[dict], plano: Plano) -> str:
    r = plano.rotulos
    return "".join(
        f'<article><div class="kicker">{_texto(r.capitulo)} {i}</div><h2>{_texto(c["titulo"])}</h2>'
        + _paragrafos(c["paragrafos"])
        + f'<div class="box"><h3>{_texto(r.checklist)}</h3><ul>'
        + "".join(f"<li>{_texto(acao)}</li>" for acao in c["checklist"])
        + f'</ul></div><div class="box"><h3>{_texto(r.exercicio)}</h3>{_paragrafos([c["exercicio"]])}</div></article>'
        for i, c in enumerate(capitulos, 1)
    )


def pdfs(pasta: Path, plano: Plano, itens: list[dict], limpar, chrome: str) -> None:
    produtos = pasta / "LOJA" / "PRODUTOS"
    r = plano.rotulos
    por_handle = {p["handle"]: p for p in itens}

    def capitulos(handle: str) -> list[dict]:
        arquivo = produtos / "CONTEUDO" / f"{handle}.json"
        return json.loads(arquivo.read_text(encoding="utf-8"))["capitulos"] if arquivo.is_file() else []

    for item in itens:
        handle = item["handle"]
        destino = produtos / "PDFS" / f"{handle}.pdf"
        if destino.is_file():
            continue
        loja_controle.verificar()
        imagem = (produtos / "IMAGENS" / handle / "capa.png").resolve().as_uri()
        corpo = f'<div class="cover"><img alt="" src="{imagem}"></div><h1>{_texto(item["titulo"])}</h1>'
        corpo += _paragrafos([item["subtitulo"], r.licenca])
        indice = item["capitulos"]
        bonus = _capitulos(capitulos(handle), plano)
        if item["inclui"]:
            indice = [por_handle[incluido]["titulo"] for incluido in item["inclui"]] + ([r.bonus] if bonus else [])
        corpo += f"<h2>{_texto(r.indice)}</h2><ol>" + "".join(f"<li>{_texto(t)}</li>" for t in indice) + "</ol>"
        for incluido in item["inclui"]:
            corpo += f'<div class="part"><h1>{_texto(por_handle[incluido]["titulo"])}</h1></div>'
            corpo += _capitulos(capitulos(incluido), plano)
        if item["inclui"] and bonus:
            corpo += f'<div class="part"><h1>{_texto(r.bonus)}</h1></div>'
        corpo += bonus
        with TemporaryDirectory() as temporario:
            tmp = Path(temporario)
            documento = tmp / "livro.html"
            saida = tmp / "livro.pdf"
            documento.write_text(f'<!doctype html><meta charset="utf-8"><style>{_cores(plano)}{CSS_PDF}</style>{corpo}', encoding="utf-8")
            try:
                subprocess.run([
                    chrome, "--headless=new", "--disable-gpu", "--disable-background-networking",
                    "--no-pdf-header-footer", "--no-first-run", "--no-default-browser-check",
                    f"--user-data-dir={tmp / 'chrome'}", f"--print-to-pdf={saida}", documento.as_uri(),
                ], capture_output=True, timeout=150, check=True)
            except (OSError, subprocess.SubprocessError):
                raise ErroLoja("O navegador não conseguiu renderizar um dos PDFs.") from None
            if not saida.is_file() or saida.stat().st_size < 2000 or not limpar(str(saida)):
                raise ErroLoja("O PDF ficou inválido ou a limpeza de metadados falhou.")
            gravar(destino, saida.read_bytes())


def materiais(pasta: Path, plano: Plano, itens: list[dict], regional: dict) -> None:
    loja = pasta / "LOJA"
    m = plano.marca
    cat = [{
        "handle": p["handle"], "titulo": p["titulo"], "subtitulo": p["subtitulo"],
        "tipo": p["tipo"] or (plano.rotulos.guias if p["kind"] == "guia" else plano.rotulos.combos),
        "kind": p["kind"], "digital": True, "inclui": p["inclui"],
        "descricao_html": _paragrafos(p["descricao"]),
        "variantes": p["variantes"], "imagens": [{"angulo": "capa", "prompt": p["capa"], "alt": p["titulo"]}],
        "conteudo": {"capitulos": [{"titulo": titulo} for titulo in p["capitulos"]]},
    } for p in itens]
    gravar_json(loja / "PRODUTOS" / "produtos.json", {
        "modelo": "infoproduto", "marca": m.generated_brand, "moeda": regional["currency"], "produtos": cat,
    })
    gravar_json(loja / "MARCA" / "marca.json", {
        **m.model_dump(), "nome": m.generated_brand, "nicho": m.generated_niche, "slogan_principal": m.slogan,
        "paleta": dict(zip(
            ("primaria", "secundaria", "destaque", "fundo", "texto"),
            (m.primary_color, m.secondary_colors[0], m.accent_color, m.background_color, m.text_color),
        )),
    })
    gravar_json(loja / "REDES SOCIAIS" / "plano.json", [post.model_dump() for post in plano.redes])
    gravar_json(loja / "FAQ.json", [item.model_dump() for item in plano.faq])
    gravar(loja / "TIPO-PRODUTO.txt", b"infoproduto\n")
    lista = "\n".join(f"- {p['titulo']} → {p['handle']}.pdf" for p in itens)
    gravar(loja / "PRODUTOS" / "ENTREGA-DIGITAL.txt", (
        "1. No admin da Shopify, instale o app oficial Digital Products e selecione os produtos em rascunho.\n"
        "2. Anexe o PDF correspondente e escolha Send automatically.\n"
        "3. Faça um pedido de teste e confira se o cliente recebe o link e o PDF correto antes de ativar as vendas.\n\n"
        + lista + "\n"
    ).encode())


def politicas(pasta: Path, regional: dict, empresa: dict, plano: Plano, itens: list[dict], chave: str, modelo: str, *, textos=None) -> None:
    loja = pasta / "LOJA"
    saida = loja / "POLITICAS"
    script = ferramenta("gerar_politicas.py")
    if not script.is_file():
        raise ErroLoja("A skill criar-loja-payments está sem o gerador de políticas.")
    codigos = regional["market"].upper().split(",")
    suportados = {"GB": "UK", "UK": "UK", "US": "US"}
    mercados = sorted({suportados[c.strip()] for c in codigos if c.strip() in suportados})
    python = shutil.which("python3") if getattr(sys, "frozen", False) else sys.executable
    if not python:
        raise ErroLoja("Instale o Python 3 para executar o gerador de políticas da skill.")
    if (saida / 'REVISAR.txt').is_file():
        return
    if textos is None:
        textos = loja_politicas.redigir(plano, itens, regional, chave, modelo)
    for codigo in mercados or ["US"]:
        with TemporaryDirectory() as temp:
            # Use uma cópia privada dos modelos, sem alterar a skill compartilhada.
            gerador = script
            modelos = script.parent.parent / 'modelos-politicas'
            if modelos.is_dir():
                gerador = Path(temp) / 'scripts' / script.name
                gerador.parent.mkdir()
                shutil.copy2(script, gerador)
                for modulo in ('ajustar_politica.py', 'padroes_loja.py'):
                    shutil.copy2(script.parent / modulo, gerador.parent / modulo)
                for caminho in (Path(f'{codigo}.md'), Path('infoproduto/digital.md')):
                    modelo = (modelos / caminho).read_text(encoding='utf-8')
                    gravar(Path(temp) / 'modelos-politicas' / caminho, loja_politicas.sem_privacidade(modelo).encode())
            dados = Path(temp) / "dados.json"
            gravar_json(dados, loja_campos_politicas.para_modelo(empresa))
            try:
                subprocess.run([
                    python, "-I", str(gerador), str(dados), str(loja / "MARCA" / "marca.json"),
                    str(Path(temp) / codigo), "--mercados", codigo,
                ], capture_output=True, check=True, timeout=40)
            except (OSError, subprocess.SubprocessError):
                raise ErroLoja(f"O gerador da skill não conseguiu preparar as políticas de {codigo}.") from None
            loja_politicas.personalizar(Path(temp) / codigo, codigo, plano.marca, textos, empresa)
            shutil.copytree(Path(temp) / codigo, saida / codigo, dirs_exist_ok=True)
            (saida / codigo / 'SHOPIFY' / 'PRIVACY_POLICY.html').unlink(missing_ok=True)
    revisao = [c.strip() for c in codigos if c.strip() not in suportados]
    nota = "Revise os dados comerciais e as regras do mercado antes de publicar as políticas.\n"
    if revisao:
        nota += "Mercados sem modelo digital da skill: " + ", ".join(revisao) + ". O texto em inglês serve de referência.\n"
    gravar(saida / "REVISAR.txt", nota.encode())


def compactar(pasta: Path) -> Path:
    destino = pasta / "loja-infoprodutos.zip"
    provisoria = pasta / "loja-infoprodutos.zip.parcial"
    with ZipFile(provisoria, "w", ZIP_DEFLATED) as zipado:
        for arquivo in sorted((pasta / "LOJA").rglob("*")):
            if arquivo.is_file() and not arquivo.name.endswith((".parcial", ".imagem-pendente")):
                zipado.write(arquivo, arquivo.relative_to(pasta))
    provisoria.replace(destino)
    return destino
