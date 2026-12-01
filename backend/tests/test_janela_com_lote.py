from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
especificacao = importlib.util.spec_from_file_location("app_entry_do_teste", RAIZ / "app_entry.py")
app_entry = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(app_entry)


class Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def servidor_dizendo(corpo: dict):
    pedidos = []

    def abrir(url, timeout):
        pedidos.append(url)
        return Resposta(json.dumps(corpo).encode())

    return abrir, pedidos


def test_lote_andando_pergunta_ao_manager_e_le_o_estado():
    abrir, pedidos = servidor_dizendo({"existe": True, "ativo": True})

    assert app_entry.lote_andando(abrir) is True
    assert pedidos == ["http://127.0.0.1:8080/api/aquecimento/lote"]


def test_sem_lote_ou_lote_terminado_fecha_sem_perguntar():
    assert app_entry.lote_andando(servidor_dizendo({"existe": False, "ativo": False, "itens": []})[0]) is False
    assert app_entry.lote_andando(servidor_dizendo({"existe": True, "ativo": False})[0]) is False


def test_manager_que_nao_responde_nao_trava_o_fechamento():
    def fora(url, timeout):
        raise OSError("sem resposta")

    assert app_entry.lote_andando(fora) is False


def test_a_pergunta_ao_fechar_avisa_que_e_como_parar_agora():
    assert "Parar agora" in app_entry.FECHAR_COM_LOTE and "não continua" in app_entry.FECHAR_COM_LOTE
