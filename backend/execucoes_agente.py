import json
import os
from datetime import datetime, timezone
from threading import RLock
from uuid import UUID

from . import database, processos_perfil

_trava = RLock()


def _arquivo(perfil, execucao):
    return database.DATA_DIR / 'execucoes' / str(UUID(str(perfil))) / f'{UUID(str(execucao))}.json'


def consultar(perfil, execucao):
    with _trava:
        arquivo = _arquivo(perfil, execucao)
        return json.loads(arquivo.read_text()) if arquivo.exists() else None


def recentes(perfil):
    pasta = database.DATA_DIR / 'execucoes' / str(UUID(str(perfil)))
    with _trava:
        arquivos = sorted(pasta.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        resumos = []
        for arquivo in arquivos[:10]:
            dados = consultar(perfil, arquivo.stem)
            confirmadas = dados['confirmadas']
            resumos.append(dict(execucao=arquivo.stem, versao=dados['versao'], estado=dados['estado'],
                                atualizado_em=dados['atualizado_em'], progresso=dados['progresso'],
                                ultima=confirmadas[-1] if confirmadas else None, proxima=dados['proxima']))
        return resumos


def registrar(perfil, execucao, versao, etapas, revisao, etapa=None, estado=None):
    if not etapas or len(set(etapas)) != len(etapas) or not set(etapas) <= processos_perfil.ETAPAS:
        raise ValueError('Etapas inválidas ou repetidas.')
    with _trava:
        atual = consultar(perfil, execucao)
        if atual is None:
            if revisao != 0 or etapa or estado:
                raise ValueError('Inicie a execução antes de registrar etapas.')
            atual = dict(versao=versao, etapas=etapas, revisao=0, confirmadas=[], proxima=etapas[0], estado='pendente')
        else:
            if (versao, etapas, revisao) != (atual['versao'], atual['etapas'], atual['revisao']):
                raise ValueError('Execução alterada. Releia o progresso e confira o contexto.')
            if not etapa or etapa != atual['proxima']:
                raise ValueError('Etapa fora de ordem ou já confirmada.')
            permitidos = {
                'pendente': {'em_andamento', 'aguardando'},
                'em_andamento': {'aguardando', 'nao_confirmado', 'confirmado', 'reconferindo'},
                'aguardando': {'reconferindo'},
                'nao_confirmado': {'reconferindo'},
                'reconferindo': {'aguardando', 'nao_confirmado', 'confirmado'},
            }
            if estado not in permitidos[atual['estado']]:
                raise ValueError('Transição inválida. Releia o progresso e confira o contexto.')
            if estado == 'confirmado':
                atual['confirmadas'].append(etapa)
                indice = len(atual['confirmadas'])
                atual['proxima'] = etapas[indice] if indice < len(etapas) else None
                atual['estado'] = 'pendente' if atual['proxima'] else 'concluido'
            else:
                atual['estado'] = estado
        atual['revisao'] += 1
        atual['atualizado_em'] = datetime.now(timezone.utc).isoformat()
        atual['progresso'] = len(atual['confirmadas']) * 100 // len(etapas)
        arquivo = _arquivo(perfil, execucao)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        temporario = arquivo.with_suffix('.tmp')
        temporario.write_text(json.dumps(atual))
        os.replace(temporario, arquivo)
        return atual
