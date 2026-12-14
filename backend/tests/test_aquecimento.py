from __future__ import annotations

import sys
import time
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from backend import (
    aquecimento,
    aquecimento_aba,
    aquecimento_janela,
    aquecimento_marca,
    aquecimento_pais,
    aquecimento_sorteio,
)
from backend import browser_manager as modulo
from backend import database as db
from backend.runtime import RuntimeConfig
from backend.servidor_restic import Restic, localizar_restic
from backend.tests.test_emprestimo import PERFIL, Macs, ReposFalsos, arvore

LISTAS = "/api/aquecimento/listas"
ESTADO = f"/api/profiles/{PERFIL}/aquecimento"
AQUECER = f"/api/profiles/{PERFIL}/aquecer"


def site(texto: str) -> dict:
    return {"texto": texto, "tipo": "notícias"}


def lista_de(textos: list[str], **paises: list[str]) -> dict:
    return {
        "geral": {"sites": [site(t) for t in textos], "buscas": []},
        **{p: {"sites": [site(t) for t in ts], "buscas": []} for p, ts in paises.items()},
    }


class AbaFalsa:
    def __init__(self, fora_do_ar: set[str], com_links: bool = True):
        self.fora_do_ar = fora_do_ar
        self.com_links = com_links
        self.url = "about:blank"
        self.pedidas: list[str] = []
        self.acoes: list[str] = []
        self.fechada = False
        self.mao = None
        self.ao_voltar: list[int] = []

    async def trazer_para_frente(self):
        self.ao_voltar.append(len(self.acoes) + len(self.pedidas))

    def soltar(self):
        self.acoes.append("soltar")

    async def ir(self, url: str):
        self.pedidas.append(url)
        if any(url.startswith(f"https://{host}") for host in self.fora_do_ar):
            return None
        self.url = url
        return url

    async def aceitar_avisos(self):
        self.acoes.append("avisos")

    async def rolar(self, pixels: int):
        self.acoes.append("rolar")

    async def links_do_site(self):
        return [f"{self.url.rstrip('/')}/materia"] if self.com_links else []

    async def clicar_em(self, url: str):
        self.acoes.append("clicar")
        self.url = url
        return url

    async def fechar(self):
        self.fechada = True


class Ambiente:
    def __init__(self, macs: Macs, client: TestClient, repos, monkeypatch: pytest.MonkeyPatch):
        self.macs, self.client, self.repos, self.mp = macs, client, repos, monkeypatch
        self.aba: AbaFalsa | None = None
        self.fora_do_ar: set[str] = set()
        self.dia = date(2026, 11, 25)
        self.agora = 0.0
        self.opcoes: list[dict] = []
        self.contexto = MagicMock(pages=[])
        self.contexto.add_init_script = AsyncMock()
        self.contexto.close = AsyncMock()
        self.abas: list[AbaFalsa] = []

    async def _abrir_aba(self, _contexto, mao=None):
        self.aba = AbaFalsa(self.fora_do_ar)
        self.aba.mao = mao
        self.abas.append(self.aba)
        return self.aba

    async def _lancar(self, **opcoes):
        self.opcoes.append(opcoes)
        return self.contexto

    async def _esperar(self, segundos: float):
        self.agora += segundos

    def preparar(self, nome: str, textos: list[str] | None = None, **perfil):
        self.macs.entrar(nome)
        if perfil:
            db.update_profile(PERFIL, **perfil)
        if textos is not None:
            atual = self.client.get(LISTAS).json()
            resposta = self.client.put(LISTAS, json={"versao": atual["versao"], "listas": lista_de(textos)})
            assert resposta.status_code == 200
        return self

    def aquecer(self):
        return self.client.post(AQUECER)

    def esperar_fim(self) -> dict:
        limite = time.monotonic() + 15
        while time.monotonic() < limite:
            estado = self.client.get(ESTADO).json()
            if estado["andamento"] is None and estado["ultimo"] is not None:
                return estado
            time.sleep(0.02)
        raise AssertionError("o aquecimento não terminou")

    def aquecer_e_esperar(self) -> dict:
        resposta = self.aquecer()
        assert resposta.status_code == 200, resposta.text
        return self.esperar_fim()


@pytest.fixture()
def ambiente(app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend import main

    repos = ReposFalsos()
    amb = Ambiente(Macs(tmp_path, monkeypatch, repos), app_client, repos, monkeypatch)
    monkeypatch.setattr(main.browser_mgr, "runtime", RuntimeConfig("linux", "native", "native-window", tmp_path))
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    monkeypatch.setattr(modulo, "launch_persistent_context_async", amb._lancar)
    monkeypatch.setattr(aquecimento_aba, "abrir_aba", amb._abrir_aba)
    monkeypatch.setattr(aquecimento_janela, "_executar", AsyncMock(return_value=None))
    monkeypatch.setattr(aquecimento, "_esperar", amb._esperar)
    monkeypatch.setattr(aquecimento, "_relogio", lambda: amb.agora)
    monkeypatch.setattr(aquecimento_marca, "hoje", lambda: amb.dia)
    monkeypatch.setattr(aquecimento, "_ativos", {})
    monkeypatch.setattr(aquecimento, "_ultimos", {})
    monkeypatch.setattr(main.browser_mgr, "running", {})
    monkeypatch.setattr(main.browser_mgr, "_launching", set())
    for metodo in ("launch", "stop"):
        monkeypatch.setattr(main.browser_mgr, metodo, getattr(modulo.BrowserManager, metodo).__get__(main.browser_mgr))
    return amb


SITES = [f"site{n}.com.br" for n in range(12)]


def test_aquecimento_conta_um_dia_visita_de_5_a_8_sites_e_fecha_a_aba(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    fim = ambiente.aquecer_e_esperar()

    aba = ambiente.aba
    assert 5 <= len(aba.pedidas) - sum(1 for u in aba.pedidas if u.endswith("/materia")) <= 8
    assert fim["ultimo"]["contou"] is True
    assert fim["marca"]["texto"] == "Aquecendo: 1 de 3 dias"
    assert aba.fechada and "rolar" in aba.acoes and "avisos" in aba.acoes
    assert ambiente.macs.trava() is None
    assert ambiente.repos.repositorios


def test_o_perfil_abre_com_o_comportamento_humano_sem_gravar_na_opcao_do_perfil(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    db.update_profile(PERFIL, humanize=False)

    ambiente.aquecer_e_esperar()

    assert ambiente.opcoes[0]["humanize"] is True
    assert not db.get_profile(PERFIL)["humanize"]


def test_o_comportamento_humano_continua_ligado_depois_de_baixar_o_perfil_do_outro_mac(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    db.update_profile(PERFIL, humanize=False)
    ambiente.aquecer_e_esperar()
    ambiente.macs.entrar("Mac B")

    ambiente.aquecer_e_esperar()

    assert [o["humanize"] for o in ambiente.opcoes] == [True, True]
    assert not db.get_profile(PERFIL)["humanize"]


def test_metade_dos_sites_visitados_conta_e_menos_que_isso_nao(ambiente: Ambiente):
    ambiente.mp.setattr(aquecimento_sorteio, "MENOS_SITES", 6)
    ambiente.mp.setattr(aquecimento_sorteio, "MAIS_SITES", 6)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    ambiente.fora_do_ar = {"a.com", "b.com", "c.com"}
    fim = ambiente.aquecer_e_esperar()
    assert "3 de 6" in fim["ultimo"]["mensagem"] and fim["ultimo"]["contou"] is True
    assert fim["marca"]["dias"] == 1

    ambiente.dia = date(2026, 11, 26)
    ambiente.fora_do_ar = {"a.com", "b.com", "c.com", "d.com"}
    fim = ambiente.aquecer_e_esperar()
    assert "2 de 6" in fim["ultimo"]["mensagem"] and fim["ultimo"]["contou"] is False
    assert fim["marca"]["dias"] == 1


def test_site_fora_do_ar_e_trocado_por_outro(ambiente: Ambiente):
    ambiente.mp.setattr(aquecimento_sorteio, "MENOS_SITES", 5)
    ambiente.mp.setattr(aquecimento_sorteio, "MAIS_SITES", 5)
    ambiente.preparar("Mac A", SITES)
    ambiente.fora_do_ar = {f"site{n}.com.br" for n in range(6)}

    fim = ambiente.aquecer_e_esperar()

    visitadas = {u for u in ambiente.aba.pedidas if u.startswith("https://") and "/materia" not in u}
    sorteados = int(fim["ultimo"]["mensagem"].split(" de ")[1].split(" ")[0])
    boas = [u for u in visitadas if not any(f"//{h}" in u for h in ambiente.fora_do_ar)]
    assert len(boas) == sorteados
    assert fim["ultimo"]["contou"] is True
    assert f"{sorteados} de {sorteados}" in fim["ultimo"]["mensagem"]


def test_dois_aquecimentos_no_mesmo_dia_valem_um_e_tres_dias_deixam_aquecido(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ambiente.aquecer_e_esperar()
    fim = ambiente.aquecer_e_esperar()
    assert fim["marca"]["dias"] == 1
    assert fim["marca"]["aquecido"] is False

    ambiente.dia = date(2026, 11, 26)
    assert ambiente.aquecer_e_esperar()["marca"]["texto"] == "Aquecendo: 2 de 3 dias"
    ambiente.dia = date(2026, 11, 27)
    fim = ambiente.aquecer_e_esperar()

    assert fim["marca"] == {"dias": 3, "ultimo": "2026-11-27", "aquecido": True, "texto": "Aquecido: 3 dias, último em 27/11"}


def test_as_visitas_do_aquecimento_ficam_marcadas(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    ambiente.aquecer_e_esperar()

    marcadas = [v["url"] for v in aquecimento_marca.visitas(PERFIL)]
    assert marcadas and set(marcadas) == set(ambiente.aba.pedidas) - {"about:blank"} | {u for u in marcadas}
    assert all(v["dia"] == "2026-11-25" for v in aquecimento_marca.visitas(PERFIL))


def test_parar_agora_nao_conta_mas_fecha_envia_e_solta(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    original = ambiente._esperar

    async def parando(segundos: float):
        aquecimento.parar(PERFIL)
        await original(segundos)

    ambiente.mp.setattr(aquecimento, "_esperar", parando)

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"]["contou"] is False and "parado" in fim["ultimo"]["mensagem"]
    assert fim["marca"]["dias"] == 0
    assert ambiente.aba.fechada
    assert ambiente.macs.trava() is None


def test_o_navegador_caindo_no_meio_nao_conta_e_ainda_solta_a_trava(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    async def quebra(url: str):
        raise RuntimeError("a janela fechou")

    async def abrir_quebrada(_contexto, _mao=None):
        aba = AbaFalsa(set())
        aba.ir = quebra
        ambiente.aba = aba
        return aba

    ambiente.mp.setattr(aquecimento_aba, "abrir_aba", abrir_quebrada)

    fim = ambiente.aquecer_e_esperar()

    assert fim["ultimo"] == {"contou": False, "mensagem": "O aquecimento foi interrompido e não contou."}
    assert fim["marca"]["dias"] == 0
    assert ambiente.macs.trava() is None


def test_lista_vazia_recusa_sem_abrir_o_perfil(ambiente: Ambiente):
    ambiente.preparar("Mac A", [])

    resposta = ambiente.aquecer()

    assert resposta.status_code == 409
    assert "lista de aquecimento está vazia" in resposta.json()["detail"]
    assert ambiente.opcoes == []
    assert ambiente.macs.trava() is None


def proxy_saindo_por(monkeypatch: pytest.MonkeyPatch, pais: str, fuso: str = "America/Sao_Paulo", ok: bool = True):
    monkeypatch.setattr(
        modulo,
        "_test_proxy_sync",
        lambda _proxy: {"ok": ok, "ip": "203.0.113.9", "country": pais, "city": "Cidade", "timezone": fuso, "latency_ms": 5}
        if ok
        else {"ok": False, "error": "Could not connect through proxy"},
    )
    monkeypatch.setattr(aquecimento_pais, "_tabela_de_fusos", lambda: {"America/Sao_Paulo": "BR", "Europe/Lisbon": "PT"})


PROXY = "http://proxy.exemplo:8080"


def test_pais_do_proxy_diferente_do_idioma_do_perfil_recusa_e_avisa(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES, proxy=PROXY, locale="pt-BR")
    proxy_saindo_por(ambiente.mp, "US")

    resposta = ambiente.aquecer()

    assert resposta.status_code == 409
    assert "O proxy sai pelo país US, mas o idioma do perfil (pt-BR) é do país BR" in resposta.json()["detail"]
    assert ambiente.opcoes == []
    assert ambiente.macs.trava() is None
    assert aquecimento_marca.marca(PERFIL)["dias"] == 0


def test_pais_do_proxy_diferente_do_fuso_do_perfil_recusa_e_avisa(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES, proxy=PROXY, timezone="America/Sao_Paulo")
    proxy_saindo_por(ambiente.mp, "PT", "Europe/Lisbon")

    resposta = ambiente.aquecer()

    assert resposta.status_code == 409
    assert "o fuso do perfil (America/Sao_Paulo) é do país BR" in resposta.json()["detail"]
    assert ambiente.opcoes == []


def test_proxy_que_nao_responde_recusa_e_avisa(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES, proxy=PROXY)
    proxy_saindo_por(ambiente.mp, "BR", ok=False)

    resposta = ambiente.aquecer()

    assert resposta.status_code == 409
    assert resposta.json()["detail"] == aquecimento.PROXY_FORA
    assert ambiente.opcoes == []


def test_pais_que_bate_aquece_com_a_lista_do_pais_e_nao_com_a_geral(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES, proxy=PROXY, locale="pt-BR", timezone="America/Sao_Paulo")
    proxy_saindo_por(ambiente.mp, "BR")
    atual = ambiente.client.get(LISTAS).json()
    daqui = lista_de(SITES, br=[f"br{n}.com.br" for n in range(6)])
    assert ambiente.client.put(LISTAS, json={"versao": atual["versao"], "listas": daqui}).status_code == 200

    ambiente.aquecer_e_esperar()

    primeiras = [u for u in ambiente.aba.pedidas if "/materia" not in u]
    assert primeiras and all("//br" in u for u in primeiras)


def test_perfil_aberto_ou_arquivado_nao_aquece(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    assert ambiente.client.post(f"/api/profiles/{PERFIL}/launch").status_code == 200

    assert ambiente.aquecer().status_code == 409
    ambiente.client.post(f"/api/profiles/{PERFIL}/stop")
    ambiente.client.post(f"/api/profiles/{PERFIL}/archive")
    arquivado = ambiente.aquecer()

    assert arquivado.status_code == 409
    assert arquivado.json()["detail"] == aquecimento.ARQUIVADO
    assert db.get_profile(PERFIL) is not None


def test_perfil_em_uso_no_outro_mac_nao_aquece_e_nada_muda(ambiente: Ambiente):
    from backend import main

    ambiente.preparar("Mac A", SITES)
    assert ambiente.client.post(f"/api/profiles/{PERFIL}/launch").status_code == 200
    ambiente.macs.entrar("Mac B")
    ambiente.mp.setattr(main.browser_mgr, "running", {})

    resposta = ambiente.aquecer()

    assert resposta.status_code == 409
    assert "Mac A" in resposta.json()["detail"]
    assert ambiente.macs.trava().mac == "Mac A"
    assert ambiente.contexto.close.await_count == 0


def test_aquecer_nao_apaga_o_que_o_perfil_ja_tinha(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    raiz = ambiente.macs.raiz
    (raiz / "Default").mkdir(parents=True)
    (raiz / "Default" / "Cookies").write_bytes(b"cookies")

    ambiente.aquecer_e_esperar()

    assert arvore(raiz)["Default/Cookies"] == b"cookies"
    assert db.get_profile(PERFIL) is not None


def test_sorteio_fica_entre_5_e_8_e_guarda_o_resto_para_trocas():
    import random

    itens = [site(f"s{n}.com") for n in range(20)]
    for semente in range(30):
        escolhidos, reservas = aquecimento_sorteio.sortear(itens, random.Random(semente))
        assert 5 <= len(escolhidos) <= 8
        assert len(escolhidos) + len(reservas) == 20
        assert not set(escolhidos) & set(reservas)
    pouco, nenhuma = aquecimento_sorteio.sortear(itens[:3], random.Random(1))
    assert len(pouco) == 3 and nenhuma == []


def test_url_do_site_aceita_endereco_com_ou_sem_https():
    assert aquecimento_sorteio.url_do_site("g1.globo.com") == "https://g1.globo.com"
    assert aquecimento_sorteio.url_do_site("http://exemplo.com/x") == "http://exemplo.com/x"


@pytest.mark.skipif(sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows")
def test_dois_managers_com_restic_de_verdade_a_marca_aparece_no_outro_mac(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from backend import main

    macs = Macs(tmp_path, monkeypatch, None)
    macs.restic = Restic(localizar_restic(), "senha-de-teste", macs.transporte.opcoes_restic(), tmp_path / "cache-restic")
    amb = Ambiente(macs, app_client, None, monkeypatch)
    monkeypatch.setattr(main.browser_mgr, "runtime", RuntimeConfig("linux", "native", "native-window", tmp_path))
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    monkeypatch.setattr(modulo, "launch_persistent_context_async", amb._lancar)
    monkeypatch.setattr(aquecimento_aba, "abrir_aba", amb._abrir_aba)
    monkeypatch.setattr(aquecimento_janela, "_executar", AsyncMock(return_value=None))
    monkeypatch.setattr(aquecimento, "_esperar", amb._esperar)
    monkeypatch.setattr(aquecimento, "_relogio", lambda: amb.agora)
    monkeypatch.setattr(aquecimento_marca, "hoje", lambda: amb.dia)
    monkeypatch.setattr(aquecimento, "_ativos", {})
    monkeypatch.setattr(aquecimento, "_ultimos", {})
    monkeypatch.setattr(main.browser_mgr, "running", {})
    monkeypatch.setattr(main.browser_mgr, "_launching", set())
    for metodo in ("launch", "stop"):
        monkeypatch.setattr(main.browser_mgr, metodo, getattr(modulo.BrowserManager, metodo).__get__(main.browser_mgr))
    amb.preparar("Mac A", SITES)
    amb.aquecer_e_esperar()
    assert amb.macs.trava() is None

    macs.entrar("Mac B")
    assert app_client.get(ESTADO).json()["marca"]["dias"] == 0
    assert app_client.post(f"/api/profiles/{PERFIL}/launch").status_code == 200
    visto_no_b = app_client.get(ESTADO).json()["marca"]
    app_client.post(f"/api/profiles/{PERFIL}/stop")
    amb.dia = date(2026, 11, 26)
    seguinte = amb.aquecer_e_esperar()

    assert visto_no_b["texto"] == "Aquecendo: 1 de 3 dias"
    assert seguinte["marca"]["texto"] == "Aquecendo: 2 de 3 dias"
    macs.entrar("Mac A")
    assert app_client.post(f"/api/profiles/{PERFIL}/launch").status_code == 200
    assert app_client.get(ESTADO).json()["marca"]["dias"] == 2
    app_client.post(f"/api/profiles/{PERFIL}/stop")
    assert macs.trava() is None


def test_marca_sem_arquivo_ou_estragada_vale_zero_dias(tmp_db: Path):
    db.create_profile("Perfil", 7, profile_id=PERFIL)
    assert aquecimento_marca.marca(PERFIL)["texto"] is None
    pasta = Path(db.user_data_dir_for(PERFIL))
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / aquecimento_marca.ARQUIVO).write_text("{ estragado", encoding="utf-8")
    assert aquecimento_marca.marca(PERFIL)["dias"] == 0
