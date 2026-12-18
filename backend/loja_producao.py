from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from contextvars import copy_context
from functools import partial
from threading import Event, Semaphore

from fastapi import HTTPException

from . import loja_controle, loja_publicar_politicas, loja_vitrine, processos_perfil
from . import loja_infoprodutos as info

_IMAGENS = Semaphore(2)


@contextmanager
def vaga_imagem():
    while not _IMAGENS.acquire(timeout=.25):
        loja_controle.verificar()
    try:
        loja_controle.verificar()
        yield
    finally:
        _IMAGENS.release()


def _executar(perfil, etapa, tarefas):
    pendentes = dict(tarefas)
    concluidas = set()
    em_curso = {}
    falha = Event()
    contexto = loja_controle.falha.set(falha)

    def executar(acao):
        loja_controle.verificar()
        return acao()

    try:
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix='loja') as pool:
            try:
                while pendentes or em_curso:
                    loja_controle.verificar()
                    for nome, (processo, mensagem, requisitos, acao) in list(pendentes.items()):
                        if requisitos <= concluidas:
                            processos_perfil.atualizar(perfil, processo, 'em_andamento', mensagem=mensagem)
                            em_curso[pool.submit(copy_context().run, executar, acao)] = nome
                            del pendentes[nome]
                    if not em_curso:
                        raise info.ErroLoja('Dependências da geração da loja inválidas.')
                    etapa(' · '.join(tarefas[n][1] for n in em_curso.values()))
                    prontas, _ = wait(em_curso, return_when=FIRST_COMPLETED)
                    for tarefa in prontas:
                        nome = em_curso.pop(tarefa)
                        processo = tarefas[nome][0]
                        try:
                            tarefa.result()
                        except (info.ErroLoja, HTTPException) as erro:
                            falha.set()
                            motivo = erro.detail if isinstance(erro, HTTPException) else str(erro)
                            processos_perfil.atualizar(perfil, processo, 'erro', mensagem=str(motivo))
                            raise
                        loja_controle.verificar()
                        concluidas.add(nome)
                        if not any(t[0] == processo for k, t in tarefas.items() if k not in concluidas):
                            processos_perfil.atualizar(perfil, processo, mensagem='Concluído')
                        elif processo == 'produtos' and 'capas' not in concluidas:
                            processos_perfil.atualizar(perfil, processo, 'aguardando', mensagem='Textos prontos. Aguardando capas para os PDFs.')
            finally:
                falha.set()
                for tarefa in em_curso:
                    tarefa.cancel()
    finally:
        loja_controle.falha.reset(contexto)


def produzir(perfil, etapa, pasta, plano, itens, regional, empresa, copys, redacao, imagens, limpar, chrome):
    loja_controle.verificar()
    loja_vitrine.materiais(pasta, plano, itens, regional)
    contatos = loja_publicar_politicas.dados_publicos(empresa, plano.marca.generated_brand, regional)
    tarefas = {
        'logo': ('imagens', 'Logo', set(), partial(imagens, 'logo')),
        'textos': ('produtos', 'Guias e combos', set(), partial(info.redigir, pasta, plano, itens, regional, *redacao)),
        'politicas': ('politicas', 'Políticas', set(), partial(loja_vitrine.politicas, pasta, regional, contatos, plano, itens, *copys)),
        'marca': ('imagens', 'Banners e variações', {'logo'}, partial(imagens, 'marca')),
        'capas': ('imagens', 'Capas dos produtos', {'logo'}, partial(imagens, 'capas')),
        'tema': ('tema', 'Montando o tema', {'marca'}, partial(loja_vitrine.pacote_vitrine, pasta, plano, itens, contatos)),
        'pdfs': ('produtos', 'Montando PDFs', {'textos', 'capas'}, partial(loja_vitrine.pdfs, pasta, plano, itens, limpar, chrome)),
    }
    _executar(perfil, etapa, tarefas)
