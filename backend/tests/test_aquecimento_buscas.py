from __future__ import annotations

import random
import re

import pytest

from backend import aquecimento_aba, aquecimento_busca, aquecimento_busca_aba, aquecimento_sorteio
from backend import database as db
from backend.tests.test_aquecimento import (
    PERFIL,
    PROXY,
    SITES,
    AbaFalsa,
    Ambiente,
    ambiente,  # noqa: F401
    proxy_saindo_por,
)
from backend.tests.test_emprestimo import arvore

GOOGLE = "https://www.google.com/search?q=x"
NO_BRASIL = {"proxy": PROXY, "locale": "pt-BR", "timezone": "America/Sao_Paulo"}
COMUM = "https://resultado.exemplo/materia"
PATROCINADO = "https://anuncio.exemplo/oferta"


def busca(texto: str, com_cidade: bool = False) -> dict:
    return {"texto": texto, "tipo": "serviços públicos", "com_cidade": com_cidade}


class AbaComBuscaFalsa(AbaFalsa):
    def __init__(self, fora_do_ar: set[str], resultados: list[dict], desafio: bool = False, caixa: bool = True):
        super().__init__(fora_do_ar)
        self.resultados, self.desafio, self.caixa = resultados, desafio, caixa
        self.digitado: list[tuple[str, str]] = []
        self.cliques: list[str] = []

    async def buscar_no_google(self, texto: str) -> str:
        self.digitado.append(("google", texto))
        self.url = GOOGLE
        return aquecimento_busca_aba.BUSCA_COM_DESAFIO if self.desafio else aquecimento_busca_aba.BUSCA_FEITA

    async def resultados_do_google(self) -> list[dict]:
        return self.resultados

    async def clicar_resultado(self, url: str):
        self.cliques.append(url)
        self.url = url
        return url

    async def buscar_no_site(self, texto: str) -> bool:
        self.digitado.append(("site", texto))
        return self.caixa

    async def links_de_fora(self) -> list[str]:
        return ["https://outro.exemplo/pagina"]

    async def clicar_em_link_de_fora(self, url: str):
        self.cliques.append(url)
        self.url = url
        return url


def preparar_buscas(amb: Ambiente, buscas: list[dict], resultados=None, quantas=1, no_site=0.0, perfil=None, **aba):
    amb.preparar("Mac A", **(perfil or {}))
    atual = amb.client.get("/api/aquecimento/listas").json()
    listas = {
        "geral": {"sites": [{"texto": t, "tipo": "notícias"} for t in SITES], "buscas": buscas},
    }
    guardou = amb.client.put("/api/aquecimento/listas", json={"versao": atual["versao"], "listas": listas})
    assert guardou.status_code == 200
    amb.mp.setattr(aquecimento_busca, "MENOS_BUSCAS", quantas)
    amb.mp.setattr(aquecimento_busca, "MAIS_BUSCAS", quantas)
    amb.mp.setattr(aquecimento_busca, "CHANCE_NO_SITE", no_site)
    amb.mp.setattr(aquecimento_busca, "CHANCE_DE_SEGUIR_LINK_DE_FORA", 0.0)
    amb.mp.setattr(aquecimento_sorteio, "MENOS_SITES", 5)
    amb.mp.setattr(aquecimento_sorteio, "MAIS_SITES", 5)

    async def abrir(_contexto, mao=None):
        amb.aba = AbaComBuscaFalsa(amb.fora_do_ar, resultados if resultados is not None else [], **aba)
        amb.aba.mao = mao
        return amb.aba

    amb.mp.setattr(aquecimento_aba, "abrir_aba", abrir)
    return amb


def test_resultado_patrocinado_nunca_e_clicado(ambiente: Ambiente):  # noqa: F811
    resultados = [{"url": PATROCINADO, "patrocinado": True}, {"url": COMUM, "patrocinado": False}]
    preparar_buscas(ambiente, [busca("receita de bolo")], resultados)

    fim = ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("google", "receita de bolo")]
    assert ambiente.aba.cliques == [COMUM]
    assert PATROCINADO not in ambiente.aba.pedidas
    assert fim["ultimo"]["contou"] is True


def test_so_resultado_patrocinado_na_pagina_nao_clica_em_nada(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": PATROCINADO, "patrocinado": True}])

    fim = ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("google", "receita de bolo")]
    assert ambiente.aba.cliques == []
    assert fim["ultimo"]["contou"] is True


def test_busca_com_cidade_ganha_a_cidade_de_saida_do_proxy_no_fim(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("farmácia aberta", com_cidade=True)], [{"url": COMUM, "patrocinado": False}], perfil=NO_BRASIL)
    proxy_saindo_por(ambiente.mp, "BR")

    ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("google", "farmácia aberta Cidade")]


def test_busca_sem_cidade_nao_ganha_cidade(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": COMUM, "patrocinado": False}], perfil=NO_BRASIL)
    proxy_saindo_por(ambiente.mp, "BR")

    ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("google", "receita de bolo")]


def test_busca_com_cidade_sem_cidade_de_saida_nao_e_feita(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("farmácia aberta", com_cidade=True)], [{"url": COMUM, "patrocinado": False}])

    fim = ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == []
    assert fim["ultimo"]["contou"] is True


def test_desafio_de_robo_desiste_sem_tentar_nao_busca_mais_no_google_e_anota(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("um"), busca("dois")], [{"url": COMUM, "patrocinado": False}], quantas=2, desafio=True)

    fim = ambiente.aquecer_e_esperar()

    aba = ambiente.aba
    assert len(aba.digitado) == 1
    assert aba.cliques == []
    assert fim["ultimo"]["contou"] is True
    assert "robô" in fim["ultimo"]["mensagem"]
    assert fim["ultimo"]["avisos"] == [aquecimento_busca.DESAFIO_ANOTADO]
    assert len([u for u in aba.pedidas if "/materia" not in u]) == 5
    assert db.get_profile(PERFIL) is not None
    assert ambiente.macs.trava() is None


def test_resultado_visitado_conta_como_mais_um_site(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": COMUM, "patrocinado": False}])

    fim = ambiente.aquecer_e_esperar()

    assert "6 de 6 sites visitados" in fim["ultimo"]["mensagem"]
    assert any(u.startswith(COMUM) for u in ambiente.aba.cliques)
    assert "avisos" not in fim["ultimo"]


def test_resultado_que_nao_abre_nao_conta_nem_derruba_o_aquecimento(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": COMUM, "patrocinado": False}])

    async def nao_abre(_self, _url):
        return None

    ambiente.mp.setattr(AbaComBuscaFalsa, "clicar_resultado", nao_abre)
    fim = ambiente.aquecer_e_esperar()

    assert "5 de 5 sites visitados" in fim["ultimo"]["mensagem"]


def test_as_vezes_segue_um_link_para_outro_site_e_volta_para_a_lista(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": COMUM, "patrocinado": False}])
    ambiente.mp.setattr(aquecimento_busca, "CHANCE_DE_SEGUIR_LINK_DE_FORA", 1.0)

    fim = ambiente.aquecer_e_esperar()

    aba = ambiente.aba
    assert aba.cliques == [COMUM, "https://outro.exemplo/pagina"]
    assert fim["ultimo"]["contou"] is True
    assert len([u for u in aba.pedidas if "/materia" not in u and u.startswith("https://site")]) >= 5


def test_busca_no_proprio_site_digita_la_e_nao_usa_o_google(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [], no_site=1.0)

    fim = ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("site", "receita de bolo")]
    assert not any("google" in u for u in ambiente.aba.pedidas)
    assert fim["ultimo"]["contou"] is True
    assert "5 de 5 sites visitados" in fim["ultimo"]["mensagem"]


def test_site_sem_caixa_de_busca_segue_sem_buscar(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [], no_site=1.0, caixa=False)

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"]["contou"] is True
    assert db.get_profile(PERFIL) is not None


def test_lista_de_buscas_vazia_so_nao_busca(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [], [{"url": COMUM, "patrocinado": False}], quantas=2)

    fim = ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == []
    assert fim["ultimo"]["contou"] is True
    assert fim["marca"]["dias"] == 1


def test_busca_que_quebra_nao_derruba_o_aquecimento_nem_apaga_nada(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("receita de bolo")], [])
    raiz = ambiente.macs.raiz
    (raiz / "Default").mkdir(parents=True)
    (raiz / "Default" / "Cookies").write_bytes(b"cookies")

    async def quebra(_self, _texto):
        raise RuntimeError("a página sumiu")

    ambiente.mp.setattr(AbaComBuscaFalsa, "buscar_no_google", quebra)
    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"]["contou"] is True
    assert arvore(raiz)["Default/Cookies"] == b"cookies"


def test_a_busca_vem_da_lista_do_pais_de_saida_do_proxy(ambiente: Ambiente):  # noqa: F811
    preparar_buscas(ambiente, [busca("busca geral")], [{"url": COMUM, "patrocinado": False}], perfil=NO_BRASIL)
    atual = ambiente.client.get("/api/aquecimento/listas").json()
    listas = {**atual["listas"], "br": {"sites": [], "buscas": [busca("busca do brasil")]}}
    assert ambiente.client.put("/api/aquecimento/listas", json={"versao": atual["versao"], "listas": listas}).status_code == 200
    proxy_saindo_por(ambiente.mp, "BR")

    ambiente.aquecer_e_esperar()

    assert ambiente.aba.digitado == [("google", "busca do brasil")]


def test_sorteio_faz_de_0_a_2_buscas_das_que_a_lista_tem():
    itens = [busca(f"b{n}") for n in range(10)]
    listas = {"geral": {"sites": [], "buscas": itens}}
    quantas = set()
    for semente in range(60):
        plano = aquecimento_busca.planejar(listas, {}, 6, random.Random(semente))
        quantas.add(plano.restantes())
        assert len({b.texto for b in plano.pendentes}) == plano.restantes()
        assert all(0 <= b.ponto < 6 for b in plano.pendentes)
    assert quantas == {0, 1, 2}
    assert aquecimento_busca.planejar({"geral": {"sites": [], "buscas": []}}, {}, 6, random.Random(1)).restantes() == 0


def test_escolher_resultado_ignora_patrocinado_buscador_e_arquivo():
    resultados = [
        {"url": PATROCINADO, "patrocinado": True},
        {"url": "https://www.google.com/search?q=outra", "patrocinado": False},
        {"url": "https://exemplo.com/login", "patrocinado": False},
        {"url": "https://exemplo.com/relatorio.pdf", "patrocinado": False},
        {"url": COMUM, "patrocinado": False},
    ]
    for semente in range(20):
        assert aquecimento_busca.escolher_resultado(resultados, random.Random(semente)) == COMUM
    assert aquecimento_busca.escolher_resultado(resultados[:1], random.Random(1)) is None


class AncoraFalsa:
    def __init__(self, href: str, rel: str | None = None, anuncio: bool = False):
        self.atributos, self.anuncio = {"href": href, "rel": rel}, anuncio

    async def get_attribute(self, nome: str):
        return self.atributos.get(nome)

    def locator(self, _seletor: str):
        return ContagemFalsa(1 if self.anuncio else 0)


class ContagemFalsa:
    def __init__(self, total: int, itens: list | None = None):
        self.total, self.itens = total, itens or []

    async def count(self) -> int:
        return self.total

    def nth(self, indice: int):
        return self.itens[indice]


class PaginaFalsa:
    def __init__(self, url: str, ancoras: list[AncoraFalsa], desafio: bool = False, texto: bool = False):
        self.url, self.ancoras, self.desafio, self.texto = url, ancoras, desafio, texto

    def locator(self, seletor: str):
        if seletor == aquecimento_busca_aba.RESULTADOS_DO_GOOGLE:
            return ContagemFalsa(len(self.ancoras), self.ancoras)
        if seletor == aquecimento_busca_aba.PEDIDO_DE_DESAFIO:
            return ContagemFalsa(1 if self.desafio else 0)
        return ContagemFalsa(len(self.ancoras) if seletor == "#rso" else 0)

    def get_by_text(self, padrao: re.Pattern):
        return ContagemFalsa(1 if self.texto else 0)


def aba_sobre(pagina: PaginaFalsa) -> aquecimento_busca_aba.AbaComBuscas:
    return aquecimento_busca_aba.AbaComBuscas(pagina)


@pytest.mark.asyncio
async def test_leitura_da_pagina_do_google_separa_anuncio_de_resultado_comum():
    pagina = PaginaFalsa(
        GOOGLE,
        [
            AncoraFalsa(PATROCINADO, anuncio=True),
            AncoraFalsa("https://www.googleadservices.com/pagead/aclk?x=1"),
            AncoraFalsa("https://patrocinado.exemplo/", rel="sponsored nofollow"),
            AncoraFalsa("https://www.google.com/search?q=relacionada"),
            AncoraFalsa(COMUM),
        ],
    )

    resultados = await aba_sobre(pagina).resultados_do_google()

    assert {r["url"]: r["patrocinado"] for r in resultados} == {
        PATROCINADO: True,
        "https://www.googleadservices.com/pagead/aclk?x=1": True,
        "https://patrocinado.exemplo/": True,
        COMUM: False,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("url", "desafio", "texto", "esperado"),
    [
        ("https://www.google.com/sorry/index?continue=x", False, False, True),
        (GOOGLE, True, False, True),
        ("https://www.google.com/", False, True, True),
        (GOOGLE, False, False, False),
    ],
)
async def test_reconhece_o_desafio_de_robo_do_google(url, desafio, texto, esperado):
    pagina = PaginaFalsa(url, [], desafio=desafio, texto=texto)

    assert await aba_sobre(pagina).tem_desafio() is esperado


@pytest.mark.asyncio
async def test_pagina_com_resultados_nao_e_desafio_so_porque_o_texto_aparece_num_resultado():
    pagina = PaginaFalsa(GOOGLE, [AncoraFalsa(COMUM)], texto=True)

    assert await aba_sobre(pagina).tem_desafio() is False
