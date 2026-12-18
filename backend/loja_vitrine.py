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


CSS_LOJA = """
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--page);color:var(--ink);
font:17px/1.65 system-ui,sans-serif}h1,h2,h3{font:500 2.4rem/1.1 Georgia,serif;margin:.5em 0}h1{font-size:clamp(2.7rem,7vw,6rem)}
a{color:inherit;text-underline-offset:.22em}img{max-width:100%;height:auto;display:block}
.wrap{width:min(90%,1180px);margin:auto}.section{padding:clamp(38px,8vw,110px) 0}
.site{position:sticky;top:0;z-index:2;background:var(--page);border-bottom:1px solid currentColor}
.site .wrap, nav{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 22px}
.site .wrap{padding:12px 0}.brand{display:flex;gap:.65em;align-items:center;font:700 1.3rem Georgia,serif}.hero{background:var(--primary);color:var(--page);
display:grid;grid-template-columns:1fr 1fr;align-items:center;min-height:56vh}
.hero .copy{padding:clamp(28px,7vw,108px)}.hero img{width:100%;height:100%;object-fit:cover;max-height:680px}
.btn,button{display:inline-block;background:var(--accent);color:#101010;padding:.75em 1.2em;border:0;
text-decoration:none;font:inherit;font-weight:650;cursor:pointer}.band{border-block:1px solid currentColor;text-align:center;padding:16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:24px 18px}
.card img{width:100%;aspect-ratio:2/3;object-fit:cover}.card h3{font-size:1.5rem}.card p{margin:.5em 0}
.split{display:grid;grid-template-columns:1fr 1fr;align-items:start;gap:48px}details{padding:12px 0;border-bottom:1px solid currentColor}
summary{cursor:pointer}footer{border-top:1px solid currentColor;padding:26px 0}
@media(max-width:650px){.hero,.split{grid-template-columns:1fr}.hero img{max-height:480px}.site nav{font-size:.85em}}
"""


def _inicio(plano: Plano, itens: list[dict], moeda: str, asset) -> str:
    m, r = plano.marca, plano.rotulos
    partes = [
        f'<section class="hero"><div class="copy"><div>{_texto(m.generated_niche)}</div>'
        f'<h1>{_texto(m.slogan)}</h1><p>{_texto(m.short_description)}</p><a class="btn" href="#guides">{_texto(r.catalogo)}</a>'
        f'</div><picture><source media="(max-width:650px)" srcset="{asset("hero-mobile.png")}"><img src="{asset("hero.png")}" alt=""></picture></section>',
        f'<div class="band">{_texto(r.entrega)}</div>',
    ]
    for kind, id_, titulo in (("guia", "guides", r.guias), ("combo", "bundles", r.combos)):
        cards = []
        for item in itens:
            if item["kind"] != kind:
                continue
            handle = item["handle"]
            preco = f'{item["variantes"][0]["preco"]:g} {_texto(moeda)}'
            cards.append(
                f'<article class="card"><a href="/products/{handle}"><img src="{asset(handle + ".png")}"'
                f' alt="{_texto(item["titulo"])}" loading="lazy"><h3>{_texto(item["titulo"])}</h3></a>'
                f'<p>{_texto(item["subtitulo"])}</p><strong>{preco}</strong></article>'
            )
        if cards:
            partes.append(f'<section id="{id_}" class="wrap section"><h2>{_texto(titulo)}</h2><div class="grid">{"".join(cards)}</div></section>')
    FAQ = "".join(f'<details><summary>{_texto(p.pergunta)}</summary><p>{_texto(p.resposta)}</p></details>' for p in plano.faq)
    partes.append(
        f'<div class="band"><img style="width:100%;max-height:120px;object-fit:cover" src="{asset("faixa.png")}" alt="" loading="lazy"></div>'
        f'<section id="about" class="wrap section split"><img src="{asset("colecao.png")}" alt="" loading="lazy">'
        f'<div><h2>{_texto(r.sobre)}</h2><p>{_texto(m.about)}</p></div></section>'
        f'<section id="faq" class="wrap section"><h2>{_texto(r.perguntas)}</h2>{FAQ}</section>'
    )
    return "".join(partes)


def pacote_vitrine(pasta: Path, plano: Plano, itens: list[dict], regional: dict) -> Path:
    loja = pasta / "LOJA"
    arquivo = loja / "TEMA" / "tema-shopify.zip"
    if arquivo.is_file():
        return arquivo
    r, m = plano.rotulos, plano.marca
    links = (
        f'<a href="/#guides">{_texto(r.guias)}</a>'
        + (f'<a href="/#bundles">{_texto(r.combos)}</a>' if any(p["inclui"] for p in itens) else "")
        + f'<a href="/#about">{_texto(r.sobre)}</a><a href="/#faq">{_texto(r.perguntas)}</a>'
    )
    cabecalho = (
        f'<header class="site"><div class="wrap"><a class="brand" href="/">{_texto(m.generated_brand)}</a>'
        f'<nav>{links}<a href="/cart">{_texto(r.carrinho)}</a></nav></div></header>'
    )
    rodape = '<footer><div class="wrap"><nav>{% for policy in shop.policies %}<a href="{{ policy.url }}">{{ policy.title | escape }}</a>{% endfor %}</nav></div></footer>'
    layout = (
        '<!doctype html><html lang="{{ request.locale.iso_code }}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ page_title | escape }}</title>'
        '{% if page_description %}<meta name="description" content="{{ page_description | escape }}">{% endif %}'
        '{{ content_for_header }}{{ "style.css" | asset_url | stylesheet_tag }}</head><body>'
        + cabecalho + '<main id="MainContent">{{ content_for_layout }}</main>' + rodape + '</body></html>'
    )
    product = (
        '<div class="wrap section split">{% if product.featured_image %}{{ product.featured_image | image_url: width: 960 | image_tag }}{% endif %}'
        '<div><h1>{{ product.title | escape }}</h1>{{ product.description }}<p>{{ product.price | money_with_currency }}</p>'
        '{% assign variant = product.selected_or_first_available_variant %}{% if variant.available %}{% form "product", product %}'
        '<input type="hidden" name="id" value="{{ variant.id }}">'
        f'<button type="submit">{_texto(r.comprar)}</button>{{% endform %}}{{% endif %}}</div></div>'
    )
    cart = (
        f'<section class="wrap section"><h1>{_texto(r.carrinho)}</h1>'
        '<form method="post" action="{{ routes.cart_url }}">{% for item in cart.items %}'
        '<p><a href="{{ item.url }}">{{ item.title | escape }}</a> × {{ item.quantity }} · {{ item.final_line_price | money_with_currency }}</p>'
        '{% endfor %}{% if cart.item_count > 0 %}<p>{{ cart.total_price | money_with_currency }}</p>'
        f'<button name="checkout">{_texto(r.finalizar)}</button>{{% endif %}}</form></section>'
    )
    ativos = {}
    for nome in ("logo", "hero", "colecao", "faixa", "hero-mobile"):
        ativo = next(
            p for p in (loja / "MARCA").glob(f"{nome}.*") if p.suffix in (".png", ".jpg", ".webp")
        )
        ativos[nome + ".png"] = ativo
    def asset(nome):
        arquivo = ativos[nome].name if nome in ativos else nome
        return '{{ "' + arquivo + '" | asset_url }}'
    inicio = _inicio(plano, itens, regional["currency"], asset)
    layout = layout.replace(
        'class="brand" href="/">',
        'class="brand" href="/"><img width="40" height="40" src="' + asset("logo.png") + '" alt="">',
        1,
    )
    with TemporaryDirectory() as tmp:
        zip_tmp = Path(tmp) / arquivo.name
        with ZipFile(zip_tmp, "w", ZIP_DEFLATED) as tema:
            tema.writestr("layout/theme.liquid", layout)
            tema.writestr("assets/style.css", _cores(plano) + CSS_LOJA)
            tema.writestr("templates/index.liquid", inicio)
            tema.writestr("templates/product.liquid", product)
            tema.writestr("templates/cart.liquid", cart)
            tema.writestr("templates/page.liquid", '<div class="wrap section"><h1>{{ page.title | escape }}</h1>{{ page.content }}</div>')
            tema.writestr("templates/404.liquid", '<div class="wrap section"><h1>404</h1><a href="/">' + _texto(r.catalogo) + '</a></div>')
            tema.writestr("config/settings_schema.json", "[]")
            tema.writestr("config/settings_data.json", '{"current":{}}')
            for ativo in ativos.values():
                tema.write(ativo, f"assets/{ativo.name}")
            for item in itens:
                handle = item["handle"]
                tema.write(loja / "PRODUTOS" / "IMAGENS" / handle / "capa.png", f"assets/{handle}.png")
        gravar(arquivo, zip_tmp.read_bytes())
    return arquivo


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
