import json
from threading import Barrier, Event
from unittest.mock import Mock

import pytest

from backend import (
    gastos_de_api,
    loja_controle,
    loja_producao,
    loja_vitrine,
    processos_perfil,
)
from backend import loja_infoprodutos as info
from backend.tests.test_loja_geracao import capitulos_teste, plano_teste


def test_frentes_paralelas_e_dependencias(tmp_path, monkeypatch):
    inicio = Barrier(3, timeout=4)
    artes = Barrier(2, timeout=4)
    tema = Event()
    pdf = Event()
    etapas = []
    registros = Mock()
    monkeypatch.setattr(processos_perfil, 'atualizar', registros)
    plano = info.Plano.model_validate(plano_teste())

    def produzir(nome):
        assert gastos_de_api.conta_atual() == 'teste'
        assert (tmp_path / 'LOJA/PRODUTOS/produtos.json').is_file()
        if nome in ('logo', 'textos', 'politicas'):
            inicio.wait()
        if nome in ('marca', 'capas'):
            assert 'logo' in etapas
            artes.wait()
        if nome == 'capas':
            assert tema.wait(4)
        if nome == 'tema':
            assert 'marca' in etapas
            tema.set()
        if nome == 'pdfs':
            assert {'textos', 'capas'} <= set(etapas)
            pdf.set()
        if nome == 'politicas':
            assert pdf.wait(4)
        etapas.append(nome)

    monkeypatch.setattr(info, 'redigir', lambda *_: produzir('textos'))
    monkeypatch.setattr(loja_vitrine, 'politicas', lambda *_: produzir('politicas'))
    monkeypatch.setattr(loja_vitrine, 'pdfs', lambda *_: produzir('pdfs'))
    monkeypatch.setattr(loja_vitrine, 'pacote_vitrine', lambda *_: produzir('tema'))
    with gastos_de_api.da_conta('teste'):
        loja_producao.produzir('perfil', Mock(), tmp_path, plano, [], {'currency': 'USD'}, {}, (), (), produzir, None, None)
    assert sorted(etapas) == sorted(['logo', 'marca', 'capas', 'textos', 'tema', 'pdfs', 'politicas'])
    for nome in ['imagens', 'produtos', 'politicas', 'tema']:
        registros.assert_any_call('perfil', nome, mensagem='Concluído')


def test_falha_preserva_motivo_e_interrompe_outras_frentes(monkeypatch):
    monkeypatch.setattr(processos_perfil, 'atualizar', Mock())
    iniciou = Event()
    concluida = Event()
    pdf = Mock()

    def falhar():
        assert iniciou.wait(3)
        raise info.ErroLoja('Falha da imagem')

    def texto():
        iniciou.set()
        assert loja_controle.falha.get().wait(3)
        concluida.set()
        loja_controle.verificar()

    with pytest.raises(info.ErroLoja, match='Falha da imagem'):
        loja_producao._executar('perfil', Mock(), {
            'artes': ('imagens', 'Capas', set(), falhar),
            'textos': ('produtos', 'Textos', set(), texto),
            'pdf': ('produtos', 'PDF', {'artes', 'textos'}, pdf),
        })
    assert concluida.is_set() and loja_controle.falha.get() is None
    pdf.assert_not_called()
    loja_controle.verificar()


def test_retomada_prioriza_mais_lotes_e_nao_repete_capitulos(tmp_path, monkeypatch):
    plano = info.Plano.model_validate(plano_teste())
    escritos = []
    itens = [{'handle': str(n), 'titulo': str(n), 'capitulos': [str(i) for i in range(n)]} for n in (2, 7, 6, 8, 0)]
    destino = tmp_path / 'LOJA/PRODUTOS/CONTEUDO/8.json'
    info.gravar_json(destino, {'capitulos': [{'titulo': str(i)} for i in range(6)]})

    def resposta(*args):
        assert gastos_de_api.conta_atual() == 'teste'
        titulos = args[4]['escrever']
        escritos.append((args[4]['produto'], titulos))
        return info.TextoDeCapitulos.model_validate(capitulos_teste(len(titulos)))

    executor = info.ThreadPoolExecutor
    monkeypatch.setattr(info, 'ThreadPoolExecutor', lambda **_: executor(max_workers=1))
    monkeypatch.setattr(info, '_resposta', resposta)
    with gastos_de_api.da_conta('teste'):
        info.redigir(tmp_path, plano, itens, {}, '', '')
        assert escritos[0][0] == '7'
        assert [t for n, t in escritos if n == '8'] == [['6', '7']]
        assert len(json.loads(destino.read_text())['capitulos']) == 8
        escritos.clear()
        info.redigir(tmp_path, plano, itens, {}, '', '')
        assert not escritos
