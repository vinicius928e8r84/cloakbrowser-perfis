from __future__ import annotations

import re

from backend import listas_registro, listas_sugestoes

PAISES = ("geral", "us", "br", "gb", "ca", "pt", "de", "fr", "es", "mx")
REDES_BANCOS_APOSTAS = (
    "facebook", "instagram", "twitter", "x.com", "tiktok", "linkedin", "pinterest", "reddit", "snapchat",
    "whatsapp", "telegram", "discord", "bet365", "betano", "betfair", "sportingbet", "pokerstars",
    "itau", "bradesco", "santander", "nubank", "caixa.gov", "paypal", "chase.com", "wellsfargo",
)
SITE = re.compile(r"^[a-z0-9]([a-z0-9.-]*[a-z0-9])?\.[a-z]{2,}$")


def listas() -> dict:
    return listas_sugestoes.sugestoes()


def test_ha_dez_listas_cada_uma_com_60_sites_e_100_buscas():
    todas = listas()
    assert tuple(todas) == PAISES
    for codigo, lista in todas.items():
        assert len(lista["sites"]) == 60, codigo
        assert len(lista["buscas"]) == 100, codigo


def test_todo_item_tem_tipo_valido_e_o_registro_aceita_as_listas():
    assert listas_registro.validar(listas()) == listas()
    for lista in listas().values():
        for item in lista["sites"] + lista["buscas"]:
            assert item["tipo"] in listas_registro.TIPOS


def test_todos_os_tipos_aparecem_em_cada_lista():
    for codigo, lista in listas().items():
        for aba in ("sites", "buscas"):
            assert {i["tipo"] for i in lista[aba]} == set(listas_registro.TIPOS), (codigo, aba)


def test_sites_sao_enderecos_simples_sem_repeticao():
    for codigo, lista in listas().items():
        textos = [i["texto"] for i in lista["sites"]]
        assert len(set(textos)) == 60, codigo
        for texto in textos:
            assert SITE.match(texto), (codigo, texto)


def test_nenhuma_lista_tem_rede_social_banco_ou_aposta():
    for codigo, lista in listas().items():
        for item in lista["sites"]:
            partes = item["texto"].split(".")
            assert not any(nome in partes or item["texto"] == nome for nome in REDES_BANCOS_APOSTAS), (codigo, item["texto"])


def test_buscas_com_cidade_existem_e_so_as_de_clima_mapas_noticias_e_servicos_locais():
    for codigo, lista in listas().items():
        com_cidade = [b for b in lista["buscas"] if b["com_cidade"]]
        assert 10 <= len(com_cidade) <= 25, codigo
        assert {b["tipo"] for b in com_cidade} <= {
            "notícias", "compras só olhando", "clima e mapas", "esportes", "serviços públicos"
        }, codigo


def test_buscas_nao_repetem_e_nao_sao_o_nome_de_um_produto():
    for codigo, lista in listas().items():
        textos = [b["texto"].casefold() for b in lista["buscas"]]
        assert len(set(textos)) == 100, codigo
        assert all(len(t.split()) >= 2 for t in textos), codigo


def test_o_idioma_de_cada_lista_bate_com_o_pais():
    marcas = {
        "geral": " the ", "br": "como ", "pt": "como ", "de": "wie ", "fr": "comment ", "es": "cómo ", "mx": "cómo ",
        "us": " the ", "gb": " the ", "ca": " the ",
    }
    for codigo, marca in marcas.items():
        textos = " ".join(f" {b['texto']} " for b in listas()[codigo]["buscas"]).lower()
        assert marca in textos, codigo


def test_cada_chamada_devolve_uma_copia_que_o_chamador_pode_mexer():
    primeira = listas_sugestoes.sugestoes()
    primeira["geral"]["sites"].clear()
    assert len(listas_sugestoes.sugestoes()["geral"]["sites"]) == 60
