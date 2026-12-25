import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from . import database, ensino_shopify, gastos_de_api, gostos_ia, modelos_da_ia, processos_perfil, processos_routes

router = APIRouter()
ETAPAS = {
    'criar_loja': 'Conferir a loja existente', 'dados': 'Dados comerciais', 'moeda': 'Moeda',
    'idioma': 'Idioma', 'mercado': 'Mercados', 'app_online': 'Loja online', 'app_clocap': 'Clocap',
    'disputas': 'Chargeflow ou Disputifier', 'aftersell': 'Aftersell', 'digital_product': 'Digital Product',
    'checkout': 'Checkout', 'payments': 'Pagamentos', 'paypal': 'PayPal', 'dynadot': 'Dynadot',
    'cloudflare': 'Cloudflare', 'dominio': 'Domínio', 'email_pedido': 'E-mail de pedido',
    'email_marketing': 'E-mail marketing', 'pixel': 'Pixel', 'webhook': 'Webhook',
}
INSTRUCAO = (
    'Oriente o titular na revisão de UMA seção de configurações da Shopify, em português do Brasil. '
    'Explique onde conferir a etapa e como validar o resultado após recarregar. Não invente valores nem '
    'afirme que viu a loja. Não solicite dados pessoais, acessos, segredos ou códigos. Não recomende '
    'compras, assinatura de planos, publicação ou alterações financeiras. Sem links. Responda em até 500 caracteres.'
)


class Consulta(BaseModel):
    model_config = ConfigDict(extra='forbid')
    etapa: str
    acao: Literal['orientar', 'conferir']


def _modelo():
    escolha = modelos_da_ia.modelo_do_agente()
    if not escolha:
        raise HTTPException(409, 'Escolha o Cérebro em Configurações → Modelos.')
    provedor, modelo = modelos_da_ia.destino(escolha)
    chave = modelos_da_ia.chave_do_provedor(provedor)
    if not chave:
        raise HTTPException(409, 'Configure a API do Cérebro em Configurações → APIs.')
    return provedor, modelo, chave


@router.post('/api/profiles/{profile_id}/shopify/guia')
def orientar(profile_id: UUID, pedido: Consulta, request: Request):
    perfil = str(profile_id)
    pessoa = processos_routes._local(perfil, request, editar=True)
    if database.get_profile(perfil).get('archived_at'):
        raise HTTPException(409, 'Restaure o perfil antes de configurar a loja.')
    if pedido.etapa not in ETAPAS:
        raise HTTPException(422, 'Etapa fora da configuração da loja.')
    registro = processos_perfil.ler(perfil).get(processos_perfil.PROCESSO, {}).get(pedido.etapa, {})
    if registro.get('estado') in ('em_andamento', 'aguardando', 'concluido'):
        raise HTTPException(409, 'A etapa mudou. Confira o progresso em Processos.')
    provedor, modelo, chave = _modelo()
    if pedido.acao == 'conferir':
        return {'modelo': modelo}
    contexto = {'etapa': ETAPAS[pedido.etapa]}
    passos = ensino_shopify.ler(perfil, pedido.etapa)['passos']
    if passos:
        contexto['demonstracao_do_titular'] = passos
    with gastos_de_api.da_conta(pessoa['id']):
        try:
            texto = gostos_ia.responder(chave, modelo, provedor, INSTRUCAO,
                [{'role': 'user', 'content': json.dumps(contexto, ensure_ascii=False)}],
                max_tokens=400, timeout=30)
        except gostos_ia.ErroDaIA as erro:
            raise HTTPException(502, 'O Cérebro não respondeu. Nenhuma etapa foi concluída.') from erro
    if not texto.strip():
        raise HTTPException(502, 'O Cérebro não retornou uma orientação.')
    return {'modelo': modelo, 'orientacao': texto.strip()[:1000]}
