from base64 import b64decode, b64encode
from hashlib import sha256
from pathlib import Path
import json
import re
from tempfile import TemporaryDirectory
from uuid import UUID
from zipfile import ZipFile, ZIP_DEFLATED

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from . import database
from .informacoes_usuario_routes import conta_local
from .loja_infoprodutos import ErroLoja, gravar, slug
from .loja_vitrine import navegador

router = APIRouter()


def arquivos(perfil):
    raiz = database.DATA_DIR / 'infoprodutos' / perfil
    loja_dir = raiz / 'Loja'
    pastas = {p.name: p for p in raiz.glob('*')}
    if not loja_dir.is_symlink():
        pastas.update((p.name, p) for p in loja_dir.glob('*'))
    for pasta in sorted(pastas.values(), key=lambda p: p.name):
        if not re.fullmatch('[0-9a-f]{24}', pasta.name) or pasta.is_symlink():
            continue
        pacote = pasta / 'loja-infoprodutos.zip'
        loja = pasta / 'LOJA'
        if not pacote.is_file() or not loja.is_dir() or loja.is_symlink():
            continue
        catalogo = json.loads((loja / 'PRODUTOS' / 'produtos.json').read_text(encoding='utf-8'))
        marca = catalogo['marca']
        nomes = {p['handle']: f"{i:02} - {slug(p['titulo'])}" for i, p in enumerate(catalogo['produtos'], 1)}
        for caminho in [pacote, *sorted(loja.rglob('*'))]:
            if not caminho.is_file() or not caminho.resolve().is_relative_to(pasta.resolve()):
                continue
            if caminho.name.endswith(('.parcial', '.imagem-pendente')):
                continue
            partes = [f"Loja · {marca} · {pasta.name[:8]}"]
            if caminho == pacote:
                nome = f'{slug(marca)}-loja-completa.zip'
            else:
                for parte in caminho.relative_to(loja).parts[:-1]:
                    partes.append(nomes.get(parte, {'PDFS': 'PDFs', 'POLITICAS': 'Políticas'}.get(parte, parte.title())))
                nome = nomes.get(caminho.stem, caminho.stem) + caminho.suffix
            chave = sha256(str(caminho.relative_to(pasta.parent)).encode()).hexdigest()
            yield caminho, {'id': chave, 'pastas': partes, 'nome': nome}


@router.get('/arquivos')
def listar(profile_id: UUID, request: Request):
    conta_local(str(profile_id), request)
    return [item for _, item in arquivos(str(profile_id))]


@router.get('/arquivos/{chave}')
def baixar(profile_id: UUID, chave: str, request: Request):
    conta_local(str(profile_id), request)
    for caminho, item in arquivos(str(profile_id)):
        if chave == item['id']:
            return FileResponse(caminho, filename=item['nome'], media_type='application/octet-stream',
                                headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})
    raise HTTPException(404, 'Arquivo da loja não encontrado.')


def otimizar(arquivo: Path):
    # Só compacta as imagens do tema; preserva capas e originais para os PDFs.
    from playwright.sync_api import sync_playwright, Error
    with ZipFile(arquivo) as origem, TemporaryDirectory() as tmp:
        imagens = [n for n in origem.namelist() if n.startswith('assets/') and n.endswith(('.png', '.jpg'))
                   and origem.getinfo(n).file_size > 200_000]
        if not imagens:
            return
        destino = Path(tmp) / arquivo.name
        trocas = {}
        try:
            with sync_playwright() as pw, ZipFile(destino, 'w', ZIP_DEFLATED) as saida:
                browser = pw.chromium.launch(executable_path=navegador(), headless=True)
                pagina = browser.new_page()
                for nome in imagens:
                    dados = origem.read(nome)
                    convertido = pagina.evaluate('''async src => {
                      const img = new Image(); img.src = 'data:image/png;base64,' + src; await img.decode();
                      const c = document.createElement('canvas');
                      c.width = img.width; c.height = img.height;
                      c.getContext('2d').drawImage(img,0,0);
                      return c.toDataURL('image/webp',0.86).split(',')[1];
                    }''', b64encode(dados).decode())
                    webp = b64decode(convertido)
                    novo = str(Path(nome).with_suffix('.webp').as_posix())
                    if len(webp) < len(dados) and webp[8:12] == b'WEBP' and novo not in origem.namelist():
                        trocas[nome] = novo
                        saida.writestr(novo, webp)
                browser.close()
                for nome in origem.namelist():
                    if nome in trocas:
                        continue
                    dados = origem.read(nome)
                    if nome.endswith(('.liquid', '.css', '.json')):
                        for antigo, novo in trocas.items():
                            dados = dados.replace(Path(antigo).name.encode(), Path(novo).name.encode())
                    saida.writestr(nome, dados)
        except Error:
            raise ErroLoja('Falha ao otimizar as imagens do tema com o navegador.') from None
        if trocas:
            origem.close()
            gravar(arquivo, destino.read_bytes())
