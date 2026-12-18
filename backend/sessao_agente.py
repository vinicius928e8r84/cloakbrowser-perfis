import asyncio
import json
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import acesso_perfis, crm_erros, crm_identidade, database
from .browser_instance import browser_mgr
from .verificacao_agente import conferir

router = APIRouter()
LIMITE_LAB = 2
_reservas = set()


async def abrir(perfil):
    if not browser_mgr.runtime.is_native:
        return await browser_mgr.launch(perfil, agente=True)
    chave = perfil['id']
    ativos = {k for k, s in browser_mgr.running.items() if getattr(s, 'agente_interno', False) is True}
    if chave in _reservas or chave in ativos:
        raise HTTPException(409, 'Perfil já aberto ou em abertura.')
    if len(ativos | _reservas) >= LIMITE_LAB:
        raise HTTPException(429, 'Limite de duas sessões do agente. Encerre uma antes de abrir outra.')
    _reservas.add(chave)
    try:
        return await browser_mgr.launch(perfil, agente=True)
    finally:
        _reservas.discard(chave)


def obter(profile_id, request):
    with crm_erros.traduzindo():
        pessoa = crm_identidade.pessoa_atual(request)
        with database.get_db() as conn:
            acesso_perfis.exigir_nivel(conn, pessoa, profile_id, 'usar')
    sessao = browser_mgr.running.get(profile_id)
    if not browser_mgr.runtime.is_native or not sessao or not sessao.agente_interno:
        raise HTTPException(409, 'A sessão do agente terminou.')
    return sessao, pessoa['id']


class Entrada(BaseModel):
    aba: str
    revisao: str
    site: str = Field(default='', max_length=255)
    rotulo: str = Field(default='', max_length=120)
    papel: Literal['heading', 'button', 'link', 'textbox', 'status'] = 'heading'
    tipo: Literal['conferir', 'clique', 'direito', 'rolar', 'tecla', 'pausar', 'retomar', 'selecionar',
                  'voltar', 'avancar', 'recarregar', 'aguardando']
    destino: str = ''
    x: float = Field(default=0, ge=0, le=1)
    y: float = Field(default=0, ge=0, le=1)
    delta: float = Field(default=0, ge=-2000, le=2000)
    tecla: str = Field(default='', max_length=12)


async def aba_atual(controle, paginas):
    abas = controle.listar(paginas)
    if controle.selecionada:
        return controle.selecionada
    for chave, pagina in reversed(abas.items()):
        if await pagina.evaluate('document.hasFocus()'):
            return chave
    if len(abas) == 1:
        return next(iter(abas))
    return None


def metadados(sessao, pessoa, aba):
    c = sessao.controle
    return {'aba': aba or '', 'revisao': c.revisao, 'modo': c.modo,
            'ocupado': c.operador not in (None, pessoa), 'conectado': bool(sessao.clientes_cdp),
            'abas': [{'id': k, 'dominio': (urlsplit(p.url).hostname or 'Aba')[:100]}
                     for k, p in c.abas.items()][:36]}


async def interagir(pagina, entrada):
    tipo = entrada.tipo
    if tipo == 'tecla':
        tecla = entrada.tecla
        if len(tecla) == 1 and tecla.isprintable():
            await pagina.keyboard.insert_text(tecla)
        elif tecla in {'Enter', 'Tab', 'Backspace', 'Escape', 'Delete', 'ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp'}:
            await pagina.keyboard.press(tecla)
        else:
            raise HTTPException(422, 'Tecla não suportada.')
    elif tipo in ('voltar', 'avancar', 'recarregar'):
        acao = {'voltar': pagina.go_back, 'avancar': pagina.go_forward, 'recarregar': pagina.reload}[tipo]
        await acao(wait_until='commit', timeout=5000)
    else:
        w, h = await pagina.evaluate('[innerWidth, innerHeight]')
        x, y = entrada.x * w, entrada.y * h
        if tipo == 'rolar':
            await pagina.mouse.move(x, y)
            await pagina.mouse.wheel(0, entrada.delta)
        else:
            await pagina.mouse.click(x, y, button='right' if tipo == 'direito' else 'left')


@router.post('/api/profiles/{profile_id}/agente')
async def acompanhar(profile_id: str, request: Request, entrada: Entrada | None = None):
    sessao, pessoa = obter(profile_id, request)
    c = sessao.controle
    async with c.trava:
        if browser_mgr.running.get(profile_id) is not sessao or c.modo == 'transferindo':
            raise HTTPException(409, 'Sessão encerrada ou em transferência.')
        c.verificar_presenca(pessoa if entrada is None else None)
        aba = await aba_atual(c, [p for p in sessao.context.pages if not p.is_closed()])
        c.observar(aba)
        if entrada is None:
            dados = metadados(sessao, pessoa, aba)
            imagem = await c.abas[aba].screenshot(type='jpeg', quality=65, scale='css', timeout=3000) if aba else b''
            return Response(imagem, media_type='image/jpeg', headers={
                'Cache-Control': 'no-store', 'X-Sessao': json.dumps(dados, separators=(',', ':'))})
        c.conferir(pessoa)
        if entrada.revisao != c.revisao or (entrada.tipo not in ('selecionar', 'retomar', 'pausar', 'aguardando')
                                          and (not aba or entrada.aba != aba)):
            raise HTTPException(409, 'A tela mudou. Confira a aba antes de continuar.')
        if c.modo == 'aguardando' and entrada.tipo != 'pausar':
            raise HTTPException(409, 'Assuma o controle e confira a tela antes de liberar.')
        if entrada.tipo == 'conferir':
            if not entrada.rotulo.strip() or c.modo != 'agente':
                raise HTTPException(409, 'Informe o alvo com o agente ativo.')
            resultado = await conferir(c.abas[aba], entrada.site, entrada.rotulo, entrada.papel)
            if resultado != 'visivel':
                c.mudar('aguardando', pessoa)
            return {**metadados(sessao, pessoa, aba), 'resultado': resultado}
        if entrada.tipo == 'retomar':
            c.mudar('agente', pessoa)
        elif entrada.tipo == 'aguardando':
            if c.modo != 'agente':
                raise HTTPException(409, 'O agente já está pausado.')
            c.mudar('aguardando', pessoa)
        else:
            if entrada.tipo == 'selecionar' and entrada.destino not in c.abas:
                raise HTTPException(409, 'A aba foi fechada.')
            c.mudar('manual', pessoa)
            if entrada.tipo == 'selecionar':
                c.selecionada = entrada.destino
                await c.abas[c.selecionada].bring_to_front()
                aba = c.selecionada
                c.observar(aba)
            elif entrada.tipo != 'pausar':
                if sessao.clientes_cdp:
                    try:
                        await asyncio.wait_for(c.desconectado.wait(), timeout=2)
                    except TimeoutError:
                        raise HTTPException(409, 'Agente pausando. Confira a imagem antes de clicar novamente.')
                    atual = await aba_atual(c, [p for p in sessao.context.pages if not p.is_closed()])
                    revisao = c.revisao
                    c.observar(atual)
                    if revisao != c.revisao or browser_mgr.running.get(profile_id) is not sessao:
                        raise HTTPException(409, 'A aba mudou durante a pausa.')
                await interagir(c.abas[aba], entrada)
        return metadados(sessao, pessoa, aba)
