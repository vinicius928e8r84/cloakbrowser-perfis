from __future__ import annotations

from datetime import date

from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import Ambiente

ambiente = base.ambiente


def aquecer_de_novo_em(amb: Ambiente, dia: int) -> None:
    amb.dia = date(2026, 12, dia)
    amb.aquecer_e_esperar()


def test_site_que_falha_3_vezes_ganha_aviso_e_2_vezes_nao(ambiente: Ambiente):
    ambiente.mp.setattr(base.aquecimento_sorteio, "MENOS_SITES", 6)
    ambiente.mp.setattr(base.aquecimento_sorteio, "MAIS_SITES", 6)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    ambiente.fora_do_ar = {"a.com"}

    aquecer_de_novo_em(ambiente, 1)
    aquecer_de_novo_em(ambiente, 2)
    assert ambiente.client.get("/api/aquecimento/falhas").json() == {"sites": {}}
    aquecer_de_novo_em(ambiente, 3)

    assert ambiente.client.get("/api/aquecimento/falhas").json() == {"sites": {"a.com": {"falhas": 3, "de": 3}}}


def test_site_que_volta_a_funcionar_perde_o_aviso(ambiente: Ambiente):
    ambiente.mp.setattr(base.aquecimento_sorteio, "MENOS_SITES", 6)
    ambiente.mp.setattr(base.aquecimento_sorteio, "MAIS_SITES", 6)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    ambiente.fora_do_ar = {"a.com"}
    for dia in (1, 2, 3):
        aquecer_de_novo_em(ambiente, dia)
    ambiente.fora_do_ar = set()

    for dia in (4, 5, 6):
        aquecer_de_novo_em(ambiente, dia)

    assert ambiente.client.get("/api/aquecimento/falhas").json() == {"sites": {}}
