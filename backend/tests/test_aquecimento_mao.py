from __future__ import annotations

import asyncio
import random
import threading
from datetime import date

import pytest

from backend import aquecimento, aquecimento_aba, aquecimento_busca, aquecimento_janela, aquecimento_mao, aquecimento_mao_aba
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import AQUECER, ESTADO, PERFIL, SITES

ambiente = base.ambiente
ASSUMIR = f"/api/profiles/{PERFIL}/aquecimento/assumir"


def combinar(amb, quando: dict[float, object], segurar: threading.Event | None = None):
    original = amb._esperar
    inicio = amb.agora
    feitos: set[float] = set()

    async def esperando(segundos: float):
        await original(segundos)
        for instante, acao in sorted(quando.items()):
            if instante not in feitos and amb.agora - inicio >= instante:
                feitos.add(instante)
                acao()
                while segurar is not None and not segurar.is_set():
                    await asyncio.sleep(0.01)

    amb.mp.setattr(aquecimento, "_esperar", esperando)
    return inicio


def mexer(amb):
    return lambda: amb.aba.mao.mexeu()


def com_sorteio_fixo(amb):
    amb.mp.setattr(aquecimento, "_sorteio", lambda: random.Random(1))


def test_a_mao_pausa_volta_depois_de_1_minuto_do_mesmo_ponto_e_o_tempo_pausado_nao_conta(ambiente):
    com_sorteio_fixo(ambiente)
    ambiente.preparar("Mac A", SITES)
    sem_mao = ambiente.aquecer_e_esperar()
    esperado = (list(ambiente.aba.pedidas), list(ambiente.aba.acoes))
    assert sem_mao["ultimo"]["contou"] is True

    ambiente.dia = date(2026, 11, 26)
    vistas: dict[str, object] = {}

    def tocar():
        ambiente.aba.mao.mexeu()
        vistas["ao_tocar"] = len(ambiente.aba.acoes) + len(ambiente.aba.pedidas)
        vistas["fase"] = aquecimento.estado(PERFIL)["andamento"]["fase"]
        vistas["toque_em"] = ambiente.agora

    combinar(ambiente, {30: tocar})
    interno = aquecimento._esperar

    async def com_vigia(segundos: float):
        await interno(segundos)
        if ambiente.aba.ao_voltar and "voltou_em" not in vistas:
            vistas["voltou_em"] = ambiente.agora

    ambiente.mp.setattr(aquecimento, "_esperar", com_vigia)
    fim = ambiente.aquecer_e_esperar()

    assert vistas["fase"] == "pausado"
    assert 60 <= vistas["voltou_em"] - vistas["toque_em"] <= 60 + aquecimento.PASSO_MAXIMO
    assert ambiente.aba.ao_voltar == [vistas["ao_tocar"]]
    assert (list(ambiente.aba.pedidas), list(ambiente.aba.acoes)) == esperado
    assert fim["ultimo"]["contou"] is True and fim["marca"]["dias"] == 2
    assert ambiente.macs.trava() is None


def test_com_gente_mexendo_menos_de_1_minuto_entre_um_toque_e_outro_segue_pausado(ambiente):
    ambiente.preparar("Mac A", SITES)
    parados: list[int] = []
    toques = {10 + 50 * n: mexer(ambiente) for n in range(4)}
    toques[10 + 50 * 3 + 1] = lambda: parados.append(len(ambiente.aba.ao_voltar))
    combinar(ambiente, toques)

    ambiente.aquecer_e_esperar()

    assert parados == [0]


def test_5_minutos_pausado_vira_uso_normal_com_a_trava_e_nao_conta(ambiente):
    from backend import main

    ambiente.preparar("Mac A", SITES)
    combinar(ambiente, {10 + 40 * n: mexer(ambiente) for n in range(12)})

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"] == {"contou": False, "mensagem": aquecimento_mao.USADO_A_MAO, "usado_a_mao": True}
    assert fim["marca"]["dias"] == 0
    assert "soltar" in ambiente.aba.acoes and not ambiente.aba.fechada
    assert PERFIL in main.browser_mgr.running
    assert ambiente.macs.trava().mac == "Mac A"
    assert ambiente.contexto.close.await_count == 0

    assert ambiente.client.post(f"/api/profiles/{PERFIL}/stop").status_code == 200
    assert ambiente.macs.trava() is None
    assert ambiente.repos.repositorios


def test_assumir_esta_janela_vira_uso_normal_na_hora_e_nada_mais_e_feito_na_aba(ambiente):
    ambiente.preparar("Mac A", SITES)
    solto = threading.Event()
    parado: list[int] = []
    combinar(ambiente, {30: lambda: (ambiente.aba.mao.mexeu(), parado.append(len(ambiente.aba.acoes)))}, solto)

    assert ambiente.aquecer().status_code == 200
    limite = 0
    while ambiente.client.get(ESTADO).json()["andamento"]["fase"] != "pausado":
        limite += 1
        assert limite < 500
    assert ambiente.client.post(ASSUMIR).json() == {"assumido": True}
    solto.set()
    fim = ambiente.esperar_fim()

    assert fim["ultimo"]["usado_a_mao"] is True and fim["ultimo"]["contou"] is False
    assert len(ambiente.aba.acoes) - 1 == parado[0] and ambiente.aba.acoes[-1] == "soltar"
    assert ambiente.macs.trava().mac == "Mac A"


def test_assumir_sem_aquecimento_andando_nao_faz_nada(ambiente):
    ambiente.preparar("Mac A", SITES)

    assert ambiente.client.post(ASSUMIR).json() == {"assumido": False}
    assert ambiente.client.post("/api/profiles/inexistente/aquecimento/assumir").status_code == 404


def test_fechar_a_janela_no_meio_para_so_este_perfil_nao_conta_e_solta_a_trava(ambiente):
    ambiente.preparar("Mac A", SITES)

    def fechar():
        ambiente.aba.mao.fechou()

        async def quebrada(*_):
            raise RuntimeError("a janela fechou")

        ambiente.aba.rolar = quebrada

    combinar(ambiente, {20: fechar})

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"] == {"contou": False, "mensagem": aquecimento_mao.JANELA_FECHADA, "janela_fechada": True}
    assert fim["marca"]["dias"] == 0
    assert ambiente.macs.trava() is None
    assert ambiente.aquecer_e_esperar()["ultimo"]["contou"] is True


def test_a_janela_abre_atras_do_programa_da_frente_e_o_programa_volta_para_a_frente(ambiente):
    ambiente.preparar("Mac A", SITES)
    passos: list[str] = []

    async def guardar():
        passos.append("guardou")
        return "com.exemplo.programa"

    async def devolver(programa):
        passos.append(f"devolveu {programa}")

    ambiente.mp.setattr(aquecimento_janela, "guardar_frente", guardar)
    ambiente.mp.setattr(aquecimento_janela, "devolver_frente", devolver)
    lancar = ambiente._lancar

    async def lancando(**opcoes):
        passos.append("abriu o navegador")
        return await lancar(**opcoes)

    ambiente.mp.setattr(base.modulo, "launch_persistent_context_async", lancando)

    ambiente.aquecer_e_esperar()

    assert passos == [
        "guardou",
        "abriu o navegador",
        "devolveu com.exemplo.programa",
        "devolveu com.exemplo.programa",
    ]


@pytest.mark.parametrize("sistema, esperado", [("darwin", ["com.exemplo.programa"]), ("linux", [])])
def test_o_programa_da_frente_so_e_lido_e_devolvido_no_mac(monkeypatch, sistema, esperado):
    respostas = {"front": "ASN:0x0-0x1:\n", "info": '"CFBundleIdentifier"="com.exemplo.programa"\n'}
    chamadas: list[tuple] = []

    async def executar(*comando):
        chamadas.append(comando)
        return respostas.get(comando[1] if comando[0] == "lsappinfo" else "")

    monkeypatch.setattr(aquecimento_janela, "_executar", executar)
    monkeypatch.setattr(aquecimento_janela.sys, "platform", sistema)

    programa = asyncio.run(aquecimento_janela.guardar_frente())
    asyncio.run(aquecimento_janela.devolver_frente(programa))

    assert [c[2] for c in chamadas if c[0] == "open"] == esperado
    assert (programa is None) == (sistema == "linux")
    assert all(c[0] == "lsappinfo" or c[0] == "open" for c in chamadas)


class SessaoFalsa:
    def __init__(self):
        self.ouvintes = {}
        self.enviados = []
        self.desligada = False

    def on(self, evento, funcao):
        self.ouvintes[evento] = funcao

    async def send(self, metodo, parametros=None):
        self.enviados.append(metodo)
        return {}

    async def detach(self):
        self.desligada = True

    def tocar(self, tipo):
        self.ouvintes["Runtime.bindingCalled"]({"name": aquecimento_mao_aba.BINDING, "payload": tipo})


class ContextoFalso:
    def __init__(self):
        self.sessoes = {}
        self.pages = []

    async def new_cdp_session(self, pagina):
        self.sessoes[pagina] = SessaoFalsa()
        return self.sessoes[pagina]

    def on(self, evento, funcao):
        pass


class PaginaFalsa:
    def __init__(self, aberta_por=None, contexto=None):
        self.aberta_por = aberta_por
        self.context = contexto or ContextoFalso()
        self.fechada = False

    def on(self, evento, funcao):
        pass

    async def opener(self):
        return self.aberta_por

    async def close(self):
        self.fechada = True


def observador():
    relogio = {"t": 0.0}
    mao = aquecimento_mao.Mao(lambda: relogio["t"])
    return aquecimento_mao_aba.Observador(mao, lambda: relogio["t"]), relogio


def test_aba_aberta_a_mao_fica_e_pausa_enquanto_janela_aberta_por_site_fecha():
    obs, _ = observador()
    por_site, a_mao = PaginaFalsa(aberta_por=object()), PaginaFalsa()

    asyncio.run(aquecimento_aba._aba_nova(por_site, obs))
    assert por_site.fechada and not obs.mao.pausada()

    asyncio.run(aquecimento_aba._aba_nova(a_mao, obs))
    assert not a_mao.fechada and obs.mao.pausada()


def test_aba_sem_dono_aberta_durante_uma_acao_do_aquecimento_e_de_site_e_fecha():
    obs, _ = observador()
    sem_dono = PaginaFalsa()

    with obs.agindo():
        asyncio.run(aquecimento_aba._aba_nova(sem_dono, obs))

    assert sem_dono.fechada and not obs.mao.pausada()


def test_depois_de_assumir_a_janela_nenhuma_aba_e_fechada():
    obs, _ = observador()
    obs.mao.assumir()
    por_site = PaginaFalsa(aberta_por=object())

    asyncio.run(aquecimento_aba._aba_nova(por_site, obs))

    assert not por_site.fechada


@pytest.mark.parametrize("tipo, conta", [("mousedown", True), ("wheel", True), ("keydown", True), ("touchstart", True),
                                         ("mousemove", False), ("resize", False), ("mouseover", False)])
def test_so_clique_rolagem_e_tecla_contam(tipo, conta):
    obs, _ = observador()

    obs.evento(tipo)

    assert obs.mao.pausada() is conta


def test_o_que_o_aquecimento_faz_sozinho_nao_conta_nem_logo_depois():
    obs, relogio = observador()

    with obs.agindo():
        obs.evento("wheel")
    relogio["t"] = aquecimento_mao_aba.FOLGA_EM_SEGUNDOS - 0.1
    obs.evento("mousedown")
    assert not obs.mao.pausada()

    relogio["t"] = aquecimento_mao_aba.FOLGA_EM_SEGUNDOS + 0.1
    obs.evento("mousedown")
    assert obs.mao.pausada()


def test_trocar_de_aba_conta_so_com_outra_aba_e_janela_nao_minimizada():
    obs, _ = observador()

    async def minimizada():
        return True

    async def na_tela():
        return False

    asyncio.run(obs.troca_de_aba())
    assert not obs.mao.pausada()

    obs.outras_abas = lambda: 1
    obs.janela_minimizada = minimizada
    asyncio.run(obs.troca_de_aba())
    assert not obs.mao.pausada()

    obs.janela_minimizada = na_tela
    asyncio.run(obs.troca_de_aba())
    assert obs.mao.pausada()


def test_o_script_que_percebe_a_mao_nao_escuta_passar_o_mouse_mover_nem_redimensionar():
    ouvidos = ("mousedown", "wheel", "keydown", "touchstart", "visibilitychange")
    for nome in ("mousemove", "mouseover", "pointermove", "resize", "blur", "focus"):
        assert nome not in aquecimento_mao_aba.SCRIPT
    assert all(nome in aquecimento_mao_aba.SCRIPT for nome in ouvidos)


@pytest.mark.parametrize("gesto, chave", [("assumir", "usado_a_mao"), ("fechou", "janela_fechada")])
def test_a_mao_no_meio_de_uma_busca_interrompe_e_nao_e_engolida_pela_busca(ambiente, gesto, chave):
    from backend.tests.test_aquecimento_buscas import COMUM, busca, preparar_buscas

    preparar_buscas(ambiente, [busca("receita de bolo")], [{"url": COMUM, "patrocinado": False}], no_site=0.0)
    from backend.tests.test_aquecimento_buscas import AbaComBuscaFalsa

    buscar = AbaComBuscaFalsa.buscar_no_google

    async def buscando(aba, texto):
        getattr(aba.mao, gesto)()
        return await buscar(aba, texto)

    ambiente.mp.setattr(AbaComBuscaFalsa, "buscar_no_google", buscando)
    ambiente.mp.setattr(aquecimento_busca, "MENOS_BUSCAS", 1)

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"][chave] is True and fim["ultimo"]["contou"] is False
    assert ambiente.aba.cliques == []
    assert fim["marca"]["dias"] == 0


def test_usar_uma_aba_aberta_a_mao_segura_a_pausa_e_leva_aos_5_minutos():
    contexto = ContextoFalso()
    obs, relogio = observador()
    a_mao = PaginaFalsa(contexto=contexto)

    asyncio.run(aquecimento_aba._aba_nova(a_mao, obs))
    assert obs.mao.pausada() and "Runtime.addBinding" in contexto.sessoes[a_mao].enviados

    situacoes = []
    for passo in range(1, 11):
        relogio["t"] = passo * 30.0
        contexto.sessoes[a_mao].tocar("keydown" if passo % 2 else "wheel")
        situacoes.append(obs.mao.avaliar())

    assert situacoes[:-1] == [aquecimento_mao.PAUSADA] * 9
    assert situacoes[-1] == aquecimento_mao.ASSUMIDA
    assert not obs.mao.retomada()


def test_o_que_o_aquecimento_faz_numa_aba_aberta_a_mao_tambem_nao_conta_como_mao():
    contexto = ContextoFalso()
    obs, _ = observador()
    a_mao = PaginaFalsa(contexto=contexto)
    asyncio.run(aquecimento_aba._aba_nova(a_mao, obs))
    obs.mao.situacao = aquecimento_mao.LIVRE

    with obs.agindo():
        contexto.sessoes[a_mao].tocar("mousedown")

    assert not obs.mao.pausada()


def test_assumir_a_janela_desliga_a_sessao_que_percebe_a_mao_em_todas_as_abas():
    async def rodar():
        contexto = ContextoFalso()
        obs, _ = observador()
        a_mao = PaginaFalsa(contexto=contexto)
        await aquecimento_aba._aba_nova(a_mao, obs)
        aba = aquecimento_aba.AbaPlaywright(PaginaFalsa(contexto=contexto), obs)
        aba.soltar()
        await asyncio.sleep(0)
        return contexto.sessoes[a_mao].desligada

    assert asyncio.run(rodar()) is True


def test_usar_a_aba_que_ja_estava_na_janela_da_sessao_restaurada_segura_a_pausa():
    async def rodar():
        contexto = ContextoFalso()
        restaurada = PaginaFalsa(contexto=contexto)
        contexto.pages.append(restaurada)

        async def nova():
            pagina = PaginaFalsa(contexto=contexto)
            contexto.pages.append(pagina)
            return pagina

        contexto.new_page = nova
        relogio = {"t": 0.0}
        mao = aquecimento_mao.Mao(lambda: relogio["t"])
        aba = await aquecimento_aba.abrir_aba(contexto, mao)
        return contexto, restaurada, aba, mao, relogio

    contexto, restaurada, aba, mao, relogio = asyncio.run(rodar())
    assert restaurada in contexto.sessoes and aba.pagina in contexto.sessoes
    assert not restaurada.fechada

    contexto.sessoes[restaurada].tocar("mousedown")
    situacoes = []
    for passo in range(1, 11):
        relogio["t"] = passo * 30.0
        contexto.sessoes[restaurada].tocar("keydown")
        situacoes.append(mao.avaliar())

    assert situacoes[:-1] == [aquecimento_mao.PAUSADA] * 9
    assert situacoes[-1] == aquecimento_mao.ASSUMIDA
    assert not mao.retomada()
