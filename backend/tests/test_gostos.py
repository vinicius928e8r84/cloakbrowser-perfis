from __future__ import annotations

import json
import logging
import random
import sqlite3
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from backend import aquecimento, aquecimento_busca, aquecimento_marca, aquecimento_sorteio, chaveiro, gostos_ia, gostos_perfil
from backend import database as db
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import PERFIL, PROXY, Ambiente, proxy_saindo_por
from backend.tests.test_lote import comecar, criar, esperar_fim, lote_limpo  # noqa: F401

ambiente = base.ambiente

CHAVE = "chave-fake-da-ia-ABCDEFGHIJKLMNOPQRSTUVWXYZ-0123456789"
SENHA_DO_PROXY = "senha-fake-do-proxy"
PROXY_COM_SENHA = f"http://usuario:{SENHA_DO_PROXY}@proxy.exemplo:8080"
RESPOSTA_BOA = {"gostos": ["esportes", "vídeo"], "cidade": "Cidade"}
ESPORTES = [f"esporte{n}.com.br" for n in range(6)]
ILEGIVEL = "a resposta da IA veio num formato que não entendi"
VIDEOS = [f"video{n}.com.br" for n in range(6)]


class IaFalsa:
    def __init__(self, monkeypatch: pytest.MonkeyPatch):
        self.pedidos: list[httpx.Request] = []
        self.resposta: dict | None = RESPOSTA_BOA
        self.status = 200
        self.erro: Exception | None = None
        self.crua: Callable[[], httpx.Response] | None = None
        monkeypatch.setattr(gostos_ia, "criar_cliente", lambda: httpx.Client(transport=httpx.MockTransport(self._atender)))

    def _atender(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        if self.erro:
            raise self.erro
        if self.crua is not None:
            return self.crua()
        texto = json.dumps(self.resposta) if isinstance(self.resposta, dict) else str(self.resposta)
        return httpx.Response(self.status, json={"content": [{"type": "text", "text": texto}]})

    def corpo(self) -> str:
        return self.pedidos[-1].content.decode("utf-8")


@pytest.fixture()
def ia(monkeypatch: pytest.MonkeyPatch) -> IaFalsa:
    return IaFalsa(monkeypatch)


@pytest.fixture()
def com_chave(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(chaveiro, "ler_chave_da_ia", lambda: CHAVE)
    monkeypatch.setattr(chaveiro, "gravar_chave_da_ia", lambda _chave: None)


@pytest.fixture(autouse=True)
def notas_limpas(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(aquecimento, "_notas", {})


def lista_com_tipos(amb: Ambiente) -> None:
    atual = amb.client.get("/api/aquecimento/listas").json()
    sites = [{"texto": t, "tipo": "esportes"} for t in ESPORTES] + [{"texto": t, "tipo": "vídeo"} for t in VIDEOS]
    buscas = [{"texto": "previsão do tempo", "tipo": "clima e mapas", "com_cidade": True}]
    resposta = amb.client.put("/api/aquecimento/listas", json={"versao": atual["versao"], "listas": {"geral": {"sites": sites, "buscas": buscas}}})
    assert resposta.status_code == 200


def espiar_o_plano(amb: Ambiente) -> list[list[str]]:
    planos: list[list[str]] = []
    original = aquecimento_busca.planejar

    def planejar(*args):
        plano = original(*args)
        planos.append([b.texto for b in plano.pendentes])
        return plano

    amb.mp.setattr(aquecimento_busca, "planejar", planejar)
    return planos


def escrever_historico(perfil: str, linhas: list[tuple[str, str]]) -> None:
    pasta = Path(db.user_data_dir_for(perfil)) / "Default"
    pasta.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(str(pasta / "History"))
    conexao.execute("CREATE TABLE urls (url TEXT, title TEXT, hidden INTEGER, last_visit_time INTEGER)")
    for ordem, (url, titulo) in enumerate(linhas):
        conexao.execute("INSERT INTO urls VALUES (?, ?, 0, ?)", (url, titulo, ordem))
    conexao.commit()
    conexao.close()


def test_o_que_vai_para_a_ia_nao_leva_senha_cookie_anexo_nem_endereco_completo(ambiente: Ambiente, ia: IaFalsa, com_chave, caplog):
    caplog.set_level(logging.DEBUG)
    ambiente.preparar("Mac A")
    lista_com_tipos(ambiente)
    proxy_saindo_por(ambiente.mp, "BR")
    db.update_profile(
        PERFIL,
        name="Loja da Ana",
        proxy=PROXY_COM_SENHA,
        notes="Gosta de futebol.\nsenha do painel: hunter2hunter2\nVeja https://painel.exemplo.com/conta/ana?ref=zzz987 ontem\nana@exemplo.com\ntoken de acesso: tk-9988",
        tags=[{"tag": "vip", "color": None}],
    )
    db.create_artifact("a1", PERFIL, "passaporte-da-ana.pdf", 10)
    raiz = Path(db.user_data_dir_for(PERFIL))
    (raiz / "Default").mkdir(parents=True, exist_ok=True)
    (raiz / "Default" / "Cookies").write_bytes(b"cookie-de-sessao-ABC123")
    aquecimento_marca.registrar(PERFIL, ["https://aquecido.exemplo.net/materia/1"])
    escrever_historico(
        PERFIL,
        [
            ("https://aquecido.exemplo.net/materia/1", "Matéria que o aquecimento abriu"),
            ("https://www.ge.globo.com/futebol/times/flamengo?sessao=segredo42", "Flamengo - notícias do time"),
            ("chrome://settings/", "Configurações"),
            ("http://203.0.113.10/admin", "Roteador"),
        ],
    )

    fim = ambiente.aquecer_e_esperar()

    corpo = ia.corpo()
    assert fim["ultimo"]["contou"] is True and len(ia.pedidos) == 1
    for proibido in (
        SENHA_DO_PROXY, "usuario", "proxy.exemplo", "hunter2", "zzz987", "tk-9988", "ana@exemplo", "/conta/ana",
        "passaporte", "cookie-de-sessao", "Cookies", "segredo42", "/futebol/times", "https://", "http://",
        "aquecido.exemplo.net", "Matéria que o aquecimento", "chrome://", "203.0.113", CHAVE,
    ):
        assert proibido not in corpo, proibido
    for esperado in ("Loja da Ana", "Gosta de futebol", "vip", "painel.exemplo.com", "ge.globo.com", "Flamengo - notícias do time"):
        assert esperado in corpo, esperado
    assert pedido_so_com_a_chave_no_cabecalho(ia)
    assert CHAVE not in caplog.text


def pedido_so_com_a_chave_no_cabecalho(ia: IaFalsa) -> bool:
    pedido = ia.pedidos[-1]
    return pedido.headers["x-api-key"] == CHAVE and str(pedido.url) == gostos_ia.ENDERECO


def test_gostos_e_cidade_ficam_no_perfil_e_a_ia_nao_e_chamada_de_novo(ambiente: Ambiente, ia: IaFalsa, com_chave):
    ambiente.preparar("Mac A")
    lista_com_tipos(ambiente)

    ambiente.aquecer_e_esperar()

    assert gostos_perfil.ler(PERFIL) == {"gostos": ["esportes", "vídeo"], "cidade": "Cidade"}
    visitados = [u for u in ambiente.aba.pedidas if u.count("/") == 2]
    assert sum(1 for u in visitados if u.removeprefix("https://") in ESPORTES + VIDEOS) == len(visitados)
    ambiente.aquecer_e_esperar()
    assert len(ia.pedidos) == 1


def test_sem_chave_o_perfil_aquece_sem_gostos_e_o_resumo_do_lote_tem_a_linha(ambiente: Ambiente, ia: IaFalsa, monkeypatch):
    monkeypatch.setattr(chaveiro, "ler_chave_da_ia", lambda: None)
    ambiente.preparar("Mac A")
    lista_com_tipos(ambiente)
    ids = criar(ambiente, 2)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    assert [i["estado"] for i in fim["itens"]] == ["contou", "contou"]
    assert ia.pedidos == []
    assert gostos_perfil.ler(ids[0]) is None
    assert fim["avisos"] == [
        {
            "tipo": "gostos_nao_descobertos",
            "titulo": "gostos não descobertos: sem chave da IA em Configurações",
            "perfis": [{"perfil_id": i, "nome": f"Loja {n:02d}"} for n, i in enumerate(ids, 1)],
        }
    ]


@pytest.mark.parametrize(
    ("ajuste", "motivo"),
    [
        ({"status": 401}, "a IA recusou a chave"),
        ({"status": 529}, "a IA respondeu com erro (529)"),
        ({"erro": httpx.ConnectError("sem rede")}, "sem internet ou a IA fora do ar"),
        ({"erro": httpx.ReadTimeout("devagar")}, "a IA não respondeu a tempo"),
        ({"crua": lambda: httpx.Response(200, headers={"content-encoding": "gzip"}, content=b"nao e gzip")}, ILEGIVEL),
        ({"crua": lambda: httpx.Response(200, content=bytes([255, 254, 32]))}, ILEGIVEL),
        ({"crua": lambda: httpx.Response(200, json=["nao", "e", "objeto"])}, ILEGIVEL),
        ({"resposta": "isto não é json"}, "a resposta da IA veio num formato que não entendi"),
        ({"resposta": {"gostos": ["pesca"], "cidade": "X"}}, "a IA não achou gostos nos dados do perfil"),
    ],
)
def test_erro_da_ia_aquece_sem_gostos_tenta_de_novo_na_proxima_e_mostra_o_motivo(
    ambiente: Ambiente, ia: IaFalsa, com_chave, caplog, ajuste, motivo
):
    caplog.set_level(logging.DEBUG)
    for campo, valor in ajuste.items():
        setattr(ia, campo, valor)
    ambiente.preparar("Mac A")
    lista_com_tipos(ambiente)
    ids = criar(ambiente, 1)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    assert fim["itens"][0]["estado"] == "contou"
    assert [a["titulo"] for a in fim["avisos"]] == [f"gostos não descobertos: {motivo}"]
    assert gostos_perfil.ler(ids[0]) is None
    assert CHAVE not in caplog.text and CHAVE not in json.dumps(fim)
    ia.erro, ia.crua, ia.status, ia.resposta = None, None, 200, RESPOSTA_BOA
    comecar(ambiente, ids)
    depois = esperar_fim(ambiente)
    assert depois["avisos"] == [] and gostos_perfil.ler(ids[0])["gostos"] == ["esportes", "vídeo"]


def test_cidade_da_pessoa_diferente_da_saida_do_proxy_aquece_sem_busca_com_cidade_e_avisa_no_lote(
    ambiente: Ambiente, ia: IaFalsa, com_chave
):
    ia.resposta = {"gostos": ["esportes"], "cidade": "Campinas"}
    ambiente.preparar("Mac A", proxy=PROXY)
    lista_com_tipos(ambiente)
    proxy_saindo_por(ambiente.mp, "BR")
    ambiente.mp.setattr(aquecimento_busca, "MENOS_BUSCAS", 1)
    ids = criar(ambiente, 1, proxy=PROXY)
    buscas = espiar_o_plano(ambiente)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    assert buscas == [[]]
    assert fim["itens"][0]["estado"] == "contou"
    assert [a["titulo"] for a in fim["avisos"]] == ["sem busca com cidade: a cidade da pessoa não é a da saída do proxy"]
    assert fim["avisos"][0]["perfis"] == [{"perfil_id": ids[0], "nome": "Loja 01"}]


def test_cidade_igual_a_da_saida_do_proxy_mantem_as_buscas_com_cidade_sem_aviso(ambiente: Ambiente, ia: IaFalsa, com_chave):
    ia.resposta = {"gostos": ["esportes"], "cidade": "CIDADE"}
    ambiente.preparar("Mac A", proxy=PROXY)
    lista_com_tipos(ambiente)
    proxy_saindo_por(ambiente.mp, "BR")
    ambiente.mp.setattr(aquecimento_busca, "MENOS_BUSCAS", 1)
    ids = criar(ambiente, 1, proxy=PROXY)
    planos = espiar_o_plano(ambiente)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    assert planos == [["previsão do tempo Cidade"]]
    assert fim["avisos"] == []


def itens_de(tipos_por_tipo: dict[str, int]) -> list[dict]:
    return [{"texto": f"{tipo}{n}.com", "tipo": tipo} for tipo, quantos in tipos_por_tipo.items() for n in range(quantos)]


def test_sorteio_de_10_pega_7_dos_gostos_e_3_de_qualquer_tipo_com_semente_fixa(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(aquecimento_sorteio, "MENOS_SITES", 10)
    monkeypatch.setattr(aquecimento_sorteio, "MAIS_SITES", 10)
    itens = itens_de({"esportes": 9, "vídeo": 9, "notícias": 12})
    gostos = ("esportes", "vídeo")
    tipo_de = {i["texto"]: i["tipo"] for i in itens}

    primeiro = aquecimento_sorteio.sortear(itens, random.Random(2024), gostos)
    de_novo = aquecimento_sorteio.sortear(itens, random.Random(2024), gostos)
    do_gosto = []
    for semente in range(300):
        escolhidos, reservas = aquecimento_sorteio.sortear(itens, random.Random(semente), gostos)
        assert len(escolhidos) == 10 and len(set(escolhidos) | set(reservas)) == 30
        do_gosto.append(sum(1 for t in escolhidos if tipo_de[t] in gostos))

    assert primeiro == de_novo
    assert len(primeiro[0]) == 10 and len(primeiro[1]) == 20
    assert min(do_gosto) == 7 and max(do_gosto) > 7
    assert sum(1 for n in do_gosto if n == 7) > 100


def test_sorteio_sem_gostos_continua_igual_e_com_poucos_do_gosto_completa_com_qualquer_tipo():
    itens = itens_de({"esportes": 2, "notícias": 12})

    assert aquecimento_sorteio.sortear(itens, random.Random(5)) == aquecimento_sorteio.sortear(itens, random.Random(5), ())
    escolhidos, _ = aquecimento_sorteio.sortear(itens, random.Random(5), ("esportes",))

    assert 5 <= len(escolhidos) <= 8
    assert {"esportes0.com", "esportes1.com"} <= set(escolhidos)
