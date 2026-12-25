import asyncio
import json
import os
import re
from pathlib import Path
from threading import RLock
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import acesso_perfis, database, processos_routes
from .browser_instance import browser_mgr

router = APIRouter()
ETAPAS = set('criar_loja dados moeda idioma mercado app_online app_clocap disputas aftersell digital_product marca imagens tema produtos checkout dominio email_pedido politicas payments paypal pixel webhook email_marketing dynadot cloudflare'.split())
ALVOS = {
    'Configurações': ['Settings'], 'Geral': ['General'], 'Loja': ['Store'], 'Detalhes da loja': ['Store details'],
    'Moeda': ['Currency', 'Store currency', 'Moeda da loja'], 'Idiomas': ['Languages'], 'Mercados': ['Markets'],
    'Aplicativos': ['Apps'], 'Checkout': [], 'Domínios': ['Domains'], 'Notificações': ['Notifications'],
    'Eventos do cliente': ['Customer events'], 'Produtos': ['Products'], 'Temas': ['Themes'], 'Políticas': ['Policies'],
    'Editar': ['Edit'], 'Gerenciar': ['Manage'], 'Salvar': ['Save'], 'Cancelar': ['Cancel'],
    'Adicionar idioma': ['Add language'], 'Loja virtual': ['Online Store'], 'Preferências': ['Preferences'],
    'Marketing': [], 'Visualizar': ['Preview'], 'Personalizar': ['Customize'], 'Voltar': ['Back'],
}
TRAVA = RLock()
PAGINAS = {}
CAPTURA = r'''({acao, nomes, chave, loja}) => {
  const anterior = window[chave];
  if (acao === 'parar') {
    anterior?.parar();
    return anterior?.itens ?? [];
  }
  if (!/^https:\/\/admin\.shopify\.com\/store\/[\w-]+(?:\/|$)/.test(location.href)) return null;
  if (anterior) {
    anterior.renovar();
    return anterior.itens.splice(0);
  }
  const itens = [];
  let timer;
  function clique(e) {
    if (!e.isTrusted || !document.hasFocus() || itens.length >= 100 || location.pathname.split('/')[2] !== loja) return;
    if (/\/(auth|login|password|payments|billing|users|security|customers|orders)(\/|$)/i.test(location.pathname)) return;
    const alvo = e.target.closest('button,a,[role="button"],[role="tab"],[role="menuitem"]');
    if (!alvo || alvo.closest('[contenteditable],form:has(input[type=password])')) return;
    const rotulo = (alvo.getAttribute('aria-label') || alvo.innerText || '').trim();
    if (Object.hasOwn(nomes, rotulo)) itens.push(nomes[rotulo]);
  }
  function parar() {
    clearTimeout(timer);
    document.removeEventListener('click', clique, true);
    delete window[chave];
  }
  function renovar() { clearTimeout(timer); timer = setTimeout(parar, 5000); }
  window[chave] = {itens, parar, renovar};
  document.addEventListener('click', clique, true);
  renovar();
  return [];
}'''


class Pedido(BaseModel):
    model_config = ConfigDict(extra='forbid')
    acao: Literal['gravar', 'ler', 'parar', 'salvar', 'apagar']
    revisao: int = Field(ge=0)
    passos: list[str] = Field(default_factory=list, max_length=100)


def _arquivo(perfil, etapa) -> Path:
    return database.DATA_DIR / 'ensino-shopify' / str(UUID(perfil)) / f'{etapa}.json'


def ler(perfil, etapa):
    if etapa not in ETAPAS:
        raise HTTPException(422, 'Etapa inválida.')
    arquivo = _arquivo(perfil, etapa)
    with TRAVA:
        dados = json.loads(arquivo.read_text()) if arquivo.is_file() else {'revisao': 0, 'passos': []}
    if any(p not in ALVOS for p in dados['passos']):
        raise HTTPException(409, 'Gravação inválida.')
    return dados


def _acesso(perfil, request):
    pessoa = processos_routes._local(perfil, request, editar=True)
    with database.get_db() as conn:
        if not acesso_perfis.pode_ver_perfil(conn, pessoa, perfil, 'usar'):
            raise HTTPException(403, 'Sem permissão de uso.')
    if database.get_profile(perfil).get('archived_at'):
        raise HTTPException(409, 'Perfil arquivado.')
    return pessoa['id']


@router.get('/api/profiles/{profile_id}/shopify/ensino/{etapa}')
def consultar(profile_id: UUID, etapa: str, request: Request):
    perfil = str(profile_id)
    _acesso(perfil, request)
    return ler(perfil, etapa)


def _salvar(perfil, etapa, pedido):
    with TRAVA:
        if ler(perfil, etapa)['revisao'] != pedido.revisao:
            raise HTTPException(409, 'Gravação alterada. Reabra a etapa.')
        passos = pedido.passos if pedido.acao == 'salvar' else []
        if (not passos and pedido.acao == 'salvar') or any(p not in ALVOS for p in passos):
            raise HTTPException(422, 'Grave pelo menos uma ação reconhecida.')
        dados = {'revisao': pedido.revisao + 1, 'passos': passos}
        arquivo = _arquivo(perfil, etapa)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = arquivo.with_suffix('.tmp')
        tmp.write_text(json.dumps(dados))
        os.replace(tmp, arquivo)
        return dados


@router.post('/api/profiles/{profile_id}/shopify/ensino/{etapa}')
async def executar(profile_id: UUID, etapa: str, pedido: Pedido, request: Request):
    perfil = str(profile_id)
    pessoa = _acesso(perfil, request)
    ler(perfil, etapa)
    if pedido.acao in ('salvar', 'apagar'):
        return _salvar(perfil, etapa, pedido)
    agora = asyncio.get_running_loop().time()
    anterior = PAGINAS.get(perfil)
    if anterior and agora - anterior[3] > 6:
        PAGINAS.pop(perfil, None)
        anterior = None
    if anterior and anterior[:2] != (pessoa, etapa):
        raise HTTPException(409, 'Já existe uma gravação neste perfil.')
    if pedido.acao == 'gravar':
        if anterior:
            raise HTTPException(409, 'Já existe uma gravação neste perfil.')
        sessao = browser_mgr.running.get(perfil)
        if not sessao or sessao.agente_interno:
            raise HTTPException(409, 'Abra o perfil em uma janela manual e entre na Shopify.')
        paginas = [p for p in sessao.context.pages if re.match(r'^https://admin\.shopify\.com/store/[\w-]+(?:/|$)', p.url)]
        if len(paginas) != 1:
            raise HTTPException(409, 'Deixe uma única aba do admin da Shopify aberta neste perfil.')
        pagina = paginas[0]
    elif anterior:
        pagina = anterior[2]
    else:
        raise HTTPException(409, 'Gravação interrompida. Retome para continuar.')
    loja = re.match(r'^https://admin\.shopify\.com/store/([\w-]+)(?:/|$)', pagina.url)
    if not loja or (anterior and anterior[4] != loja[1]):
        PAGINAS.pop(perfil, None)
        raise HTTPException(409, 'A loja mudou. Confira a aba antes de retomar.')
    PAGINAS[perfil] = (pessoa, etapa, pagina, agora, loja[1])
    nomes = {alias: nome for nome, aliases in ALVOS.items() for alias in [nome, *aliases]}
    try:
        itens = await asyncio.wait_for(pagina.evaluate(CAPTURA, {
            'acao': pedido.acao, 'nomes': nomes, 'chave': '__clocapEnsino', 'loja': loja[1],
        }), timeout=3)
        if not isinstance(itens, list):
            raise ValueError()
    except Exception as erro:
        PAGINAS.pop(perfil, None)
        raise HTTPException(409, 'A aba mudou. Confira os passos e retome a gravação.') from erro
    if pedido.acao == 'parar':
        PAGINAS.pop(perfil, None)
    else:
        registro = PAGINAS.get(perfil)
        def expirar():
            if PAGINAS.get(perfil) is registro:
                PAGINAS.pop(perfil, None)
        asyncio.get_running_loop().call_later(6, expirar)
    return {'passos': [p for p in itens[:100] if isinstance(p, str) and p in ALVOS]}
