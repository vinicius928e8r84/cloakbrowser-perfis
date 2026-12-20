from __future__ import annotations

import time
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import atualizacao, versao_combinada
from backend import atualizacao_mac as mac
from backend.atualizacao_release import AtualizacaoRecusada
from backend.tests.test_versao_combinada import NAVEGADOR, NAVEGADOR_NOVO, Macs

APP_ANTIGO = "1.0.0"
APP_NOVO = "1.1.0"


class Mac:
    def __init__(self, tmp_path: Path, macs: Macs, monkeypatch: pytest.MonkeyPatch):
        self.macs = macs
        self.mp = monkeypatch
        self.app = tmp_path / "Applications" / mac.NOME_DO_APP
        self.app.parent.mkdir()
        self.preparou: list[str] = []
        self.aplicou: list[tuple] = []
        self.saiu = 0
        self.espera: str | None = None
        self.ultimo: str | None = None
        self.erro_ao_preparar: AtualizacaoRecusada | None = None
        monkeypatch.setattr(mac, "app_instalado", lambda *a, **k: self.app)
        monkeypatch.setattr(mac, "conferir_instalacao", lambda app: None)
        monkeypatch.setattr(mac, "aplicar", lambda *a, **k: self.aplicou.append(a))
        monkeypatch.setattr(atualizacao, "_preparar", self._preparar)
        monkeypatch.setattr(atualizacao, "_sair", self._sair)
        monkeypatch.setattr(atualizacao, "motivo_de_espera", lambda: self.espera)
        monkeypatch.setattr(atualizacao, "_ultimo_lancamento", lambda: self.ultimo)
        monkeypatch.setattr(atualizacao, "AVISO_ANTES_DE_REINICIAR", 0.0)

    def _preparar(self, alvo: str, app: Path, progresso) -> None:
        if self.erro_ao_preparar:
            raise self.erro_ao_preparar
        self.preparou.append(alvo)
        mac.app_novo(app, alvo).mkdir(parents=True)

    def _sair(self) -> None:
        self.saiu += 1


@pytest.fixture(autouse=True)
def zerado():
    atualizacao._zerar()
    atualizacao._tentar_depois.clear()
    atualizacao._aplicando = False
    yield
    atualizacao._zerar()
    atualizacao._aplicando = False


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return Macs(tmp_path, monkeypatch)


@pytest.fixture()
def este(tmp_path: Path, macs: Macs, monkeypatch: pytest.MonkeyPatch):
    return Mac(tmp_path, macs, monkeypatch)


def combinar_no_servidor(client: TestClient, macs: Macs, manager: str, navegador: str) -> None:
    macs.entrar("Mac do escritório", navegador, manager=manager)
    macs.ligar(client)
    assert client.post("/api/versao-combinada/combinar", json={}).status_code == 200


def ser_este_mac(client: TestClient, macs: Macs, manager: str = APP_ANTIGO, navegador: str | None = NAVEGADOR, tier="pro"):
    macs.entrar("Mac do sócio", navegador, manager=manager, tier=tier)
    macs.ligar(client)


async def test_manager_atrasado_baixa_confere_e_troca_sozinho_quando_nada_esta_aberto(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)

    await atualizacao.ciclo()

    assert este.preparou == [APP_NOVO]
    assert len(este.aplicou) == 1
    assert este.aplicou[0][:2] == (este.app, mac.app_novo(este.app, APP_NOVO))
    assert este.saiu == 1
    assert atualizacao.estado()["manager"]["fase"] == "aplicando"
    assert atualizacao.reiniciando()


async def test_com_perfil_aberto_baixa_mas_espera_fechar_e_nao_fecha_nada(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.espera = "há perfil aberto"

    await atualizacao.ciclo()

    manager = atualizacao.estado()["manager"]
    assert este.preparou == [APP_NOVO]
    assert este.aplicou == [] and este.saiu == 0
    assert manager["fase"] == "pronta" and manager["versao"] == APP_NOVO
    assert "entra quando os perfis fecharem" in manager["mensagem"]
    assert not atualizacao.reiniciando()

    este.espera = None
    assert await atualizacao.tentar_aplicar() is True
    assert este.saiu == 1 and len(este.aplicou) == 1


async def test_perfil_aberto_no_ultimo_segundo_cancela_a_troca(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    respostas = iter([None, "há perfil aberto"])
    este.mp.setattr(atualizacao, "motivo_de_espera", lambda: next(respostas))

    await atualizacao.ciclo()

    assert este.aplicou == [] and este.saiu == 0
    assert atualizacao.estado()["manager"]["fase"] == "pronta"
    assert not atualizacao.reiniciando()


async def test_nunca_volta_para_versao_mais_antiga(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, "1.0.0", NAVEGADOR)
    ser_este_mac(app_client, macs, manager="1.1.0")

    await atualizacao.ciclo()

    assert este.preparou == [] and este.aplicou == []
    assert atualizacao.estado()["manager"]["fase"] == "em_dia"


async def test_release_novo_no_github_sem_combinada_nova_tambem_atualiza(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.ultimo = "1.2.0"

    await atualizacao.ciclo()

    assert este.preparou == ["1.2.0"]


async def test_alvo_e_o_mais_novo_entre_o_combinado_e_o_ultimo_release(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, "1.1.0", NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.ultimo = "1.3.0"
    este.espera = "há perfil aberto"

    await atualizacao.ciclo()

    assert este.preparou == ["1.3.0"]


async def test_mac_que_atualizou_primeiro_regrava_a_combinada_para_o_outro_seguir(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs, manager=APP_NOVO)

    assert app_client.get("/api/versao-combinada").json()["estado"] == "difere"
    await atualizacao.ciclo()

    estado = app_client.get("/api/versao-combinada").json()
    assert estado["estado"] == "igual"
    assert estado["combinada"]["manager"] == APP_NOVO and estado["combinada"]["por"] == "Mac do sócio"
    assert este.preparou == []


async def test_nao_regrava_a_combinada_se_o_navegador_deste_mac_esta_atras(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR_NOVO)
    ser_este_mac(app_client, macs, manager=APP_NOVO, navegador=NAVEGADOR, tier="pro")
    este.mp.setattr(versao_combinada, "baixar_navegador_oficial", lambda versao: (_ for _ in ()).throw(OSError("sem rede")))

    await atualizacao.ciclo()

    combinada = app_client.get("/api/versao-combinada").json()["combinada"]
    assert combinada["manager"] == APP_ANTIGO and combinada["navegador"] == NAVEGADOR_NOVO


async def test_nao_regrava_a_combinada_se_o_navegador_deste_mac_esta_a_frente(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs, manager=APP_NOVO, navegador=NAVEGADOR_NOVO, tier="pro")

    await atualizacao.ciclo()

    combinada = app_client.get("/api/versao-combinada").json()["combinada"]
    assert combinada["manager"] == APP_ANTIGO and combinada["navegador"] == NAVEGADOR
    assert macs.baixou == []


async def test_sem_chave_pro_nao_regrava_a_combinada(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs, manager=APP_NOVO, navegador=NAVEGADOR, tier="none")

    await atualizacao.ciclo()

    assert app_client.get("/api/versao-combinada").json()["combinada"]["manager"] == APP_ANTIGO


async def test_navegador_atrasado_baixa_sozinho_pelo_caminho_oficial_mesmo_com_perfil_aberto(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR_NOVO)
    ser_este_mac(app_client, macs, navegador=NAVEGADOR)
    este.espera = "há perfil aberto"

    await atualizacao.ciclo()

    assert macs.baixou == [NAVEGADOR_NOVO]
    assert atualizacao.estado()["navegador"]["fase"] == "em_dia"
    assert app_client.get("/api/versao-combinada").json()["estado"] == "igual"
    assert este.aplicou == []


async def test_navegador_sem_chave_pro_nao_baixa_e_avisa(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR_NOVO)
    ser_este_mac(app_client, macs, navegador=None, tier="none")

    await atualizacao.ciclo()

    navegador = atualizacao.estado()["navegador"]
    assert macs.baixou == [] and navegador["fase"] == "sem_chave"
    assert "chave Pro" in navegador["mensagem"]


async def test_navegador_mais_novo_que_o_combinado_nao_e_trocado_por_baixo(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs, navegador=NAVEGADOR_NOVO)

    await atualizacao.ciclo()

    assert macs.baixou == []


async def test_navegador_que_falha_no_download_mostra_o_motivo_e_so_tenta_de_novo_depois(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR_NOVO)
    ser_este_mac(app_client, macs, navegador=NAVEGADOR)
    chamadas = []

    def falha(versao: str) -> None:
        chamadas.append(versao)
        raise RuntimeError("sem rede")

    este.mp.setattr(versao_combinada, "baixar_navegador_oficial", falha)

    await atualizacao.ciclo()
    await atualizacao.ciclo()
    assert len(chamadas) == 1
    assert atualizacao.estado()["navegador"]["fase"] == "erro"
    assert "Não consegui baixar o navegador" in atualizacao.estado()["navegador"]["mensagem"]

    await atualizacao.ciclo(forcar=True)
    assert len(chamadas) == 2


async def test_sha256_que_nao_bate_nao_instala_e_nao_insiste(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.erro_ao_preparar = AtualizacaoRecusada("O arquivo baixado não bate com o SHA-256 publicado.", definitiva=True)

    await atualizacao.ciclo()
    await atualizacao.ciclo()

    manager = atualizacao.estado()["manager"]
    assert manager["fase"] == "erro" and "SHA-256" in manager["mensagem"]
    assert este.aplicou == [] and este.saiu == 0
    assert atualizacao._tentar_depois[f"manager:{APP_NOVO}"] > time.monotonic() + 3600


async def test_falha_ao_trocar_volta_a_aceitar_perfis(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)

    def quebra(*args, **kwargs):
        raise OSError("disco cheio")

    este.mp.setattr(mac, "aplicar", quebra)
    await atualizacao.ciclo()

    assert este.saiu == 0 and not atualizacao.reiniciando()
    assert atualizacao.estado()["manager"]["fase"] == "erro"


async def test_copia_fora_do_app_instalado_avisa_e_nao_baixa(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.mp.setattr(mac, "app_instalado", lambda *a, **k: None)

    await atualizacao.ciclo()

    manager = atualizacao.estado()["manager"]
    assert manager["fase"] == "indisponivel" and "atualize à mão" in manager["mensagem"].lower()
    assert este.preparou == []


async def test_desligado_ou_automatica_desligada_nao_fala_com_ninguem(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.mp.setattr(atualizacao, "_ler_combinada", lambda: pytest.fail("falou com o servidor"))
    este.mp.setattr(atualizacao, "_ultimo_lancamento", lambda: pytest.fail("falou com o GitHub"))

    assert app_client.put("/api/atualizacao", json={"automatica": False}).json()["automatica"] is False
    await atualizacao.ciclo()
    assert app_client.put("/api/atualizacao", json={"automatica": True}).json()["automatica"] is True
    assert app_client.put("/api/compartilhamento", json={"ligado": False}).status_code == 200
    await atualizacao.ciclo()

    assert este.preparou == [] and macs.baixou == []


async def test_desligar_com_o_ciclo_rodando_para_antes_de_procurar_no_github(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    ler = atualizacao._ler_combinada

    def ler_e_desligar():
        combinada = ler()
        atualizacao.definir_automatica(False)
        return combinada

    este.mp.setattr(atualizacao, "_ler_combinada", ler_e_desligar)
    este.mp.setattr(atualizacao, "_ultimo_lancamento", lambda: pytest.fail("foi ao GitHub com a opção desligada"))

    await atualizacao.ciclo()

    assert este.preparou == [] and este.aplicou == []
    assert atualizacao.estado()["manager"]["fase"] == "em_dia"


async def test_desligar_durante_o_download_nao_deixa_a_versao_marcada_nem_troca(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    baixar = este._preparar

    def baixar_e_desligar(alvo, app, progresso):
        baixar(alvo, app, progresso)
        atualizacao.definir_automatica(False)

    este.mp.setattr(atualizacao, "_preparar", baixar_e_desligar)

    await atualizacao.ciclo()

    assert este.aplicou == [] and este.saiu == 0
    assert atualizacao._pronta is None
    assert atualizacao.estado()["manager"]["fase"] == "em_dia"


async def test_desligar_durante_o_aviso_cancela_a_troca_do_app(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.espera = "há perfil aberto"
    await atualizacao.ciclo()
    este.mp.setattr(atualizacao, "motivo_de_espera", lambda: atualizacao.definir_automatica(False) and None)

    assert await atualizacao.tentar_aplicar() is False

    assert este.aplicou == [] and este.saiu == 0
    assert not atualizacao.reiniciando()
    assert atualizacao.estado()["manager"]["fase"] == "em_dia"


async def test_tentar_aplicar_com_a_opcao_desligada_nao_troca_nada(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.espera = "há perfil aberto"
    await atualizacao.ciclo()
    este.espera = None
    assert app_client.put("/api/atualizacao", json={"automatica": False}).status_code == 200
    atualizacao._pronta = APP_NOVO

    assert await atualizacao.tentar_aplicar() is False
    assert este.aplicou == [] and este.saiu == 0


def test_a_automatica_vem_ligada_e_so_vale_com_o_compartilhamento(app_client: TestClient, macs: Macs, este: Mac):
    macs.entrar("Mac do sócio", NAVEGADOR, manager=APP_ANTIGO)
    estado = app_client.get("/api/atualizacao").json()
    assert estado["automatica"] is True and estado["ligado"] is False
    assert estado["manager"]["fase"] == "em_dia" and estado["navegador"]["fase"] == "em_dia"


async def test_recusa_diz_que_esta_atualizando_em_vez_de_mandar_baixar_a_mao(
    app_client: TestClient, macs: Macs, este: Mac
):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR_NOVO)
    ser_este_mac(app_client, macs)
    estado = versao_combinada.conferir()
    assert "Baixar o Manager combinado" in versao_combinada.texto_da_recusa(estado)

    atualizacao._marcar("manager", "baixando", APP_NOVO, "Baixando o Manager 1.1.0 sozinho.")
    atualizacao._marcar("navegador", "baixando", NAVEGADOR_NOVO, "Baixando o navegador sozinho.")
    texto = versao_combinada.texto_da_recusa(estado)

    assert "O perfil não foi aberto." in texto
    assert "Baixando o Manager 1.1.0 sozinho." in texto and "Baixando o navegador sozinho." in texto
    assert "Baixar o Manager combinado" not in texto


async def test_durante_a_troca_nenhum_perfil_novo_abre(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_ANTIGO, NAVEGADOR)
    ser_este_mac(app_client, macs, manager=APP_ANTIGO)
    await versao_combinada.exigir_versao_combinada()

    atualizacao._aplicando = True
    with pytest.raises(versao_combinada.VersaoDiferente) as erro:
        await versao_combinada.exigir_versao_combinada()

    assert "reabre sozinho" in str(erro.value)


async def test_a_conferencia_manual_roda_um_ciclo_forcado(app_client: TestClient, macs: Macs, este: Mac):
    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.espera = "há perfil aberto"
    atualizacao._tentar_depois[f"manager:{APP_NOVO}"] = time.monotonic() + 9999

    resposta = atualizacao.pedir_conferencia()
    assert resposta["automatica"] is True
    await atualizacao._tarefa

    assert este.preparou == [APP_NOVO]


async def test_o_laco_refaz_a_tentativa_quando_o_ultimo_perfil_fecha(app_client: TestClient, macs: Macs, este: Mac):
    import asyncio

    combinar_no_servidor(app_client, macs, APP_NOVO, NAVEGADOR)
    ser_este_mac(app_client, macs)
    este.espera = "há perfil aberto"
    tarefa = asyncio.create_task(atualizacao.repetir(intervalo=3600, primeira=0.0, passo=0.01))
    try:
        for _ in range(200):
            if atualizacao.estado()["manager"]["fase"] == "pronta":
                break
            await asyncio.sleep(0.01)
        assert atualizacao.estado()["manager"]["fase"] == "pronta" and este.saiu == 0
        este.espera = None
        for _ in range(200):
            if este.saiu:
                break
            await asyncio.sleep(0.01)
        assert este.saiu == 1
    finally:
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)


def test_espera_olha_perfil_aberto_lote_e_envio(tmp_db: Path, monkeypatch: pytest.MonkeyPatch, sample_profile: dict):
    from backend import lote
    from backend.browser_instance import browser_mgr

    assert atualizacao.motivo_de_espera() is None
    with monkeypatch.context() as m:
        m.setattr(browser_mgr, "is_active", lambda perfil_id: True)
        assert "perfil aberto" in atualizacao.motivo_de_espera()
    with monkeypatch.context() as m:
        m.setattr(lote, "estado", lambda: {"ativo": True})
        assert "lote" in atualizacao.motivo_de_espera()
    with monkeypatch.context() as m:
        m.setattr(browser_mgr.emprestimo, "pendentes", lambda: ["abc"])
        assert "enviado" in atualizacao.motivo_de_espera()


async def test_espera_dos_perfis_do_inicio_acaba_mesmo_com_a_tarefa_do_inicio_rodando_para_sempre(
    tmp_db: Path, monkeypatch: pytest.MonkeyPatch
):
    import asyncio

    from backend import aquecimento_agenda
    from backend.browser_instance import browser_mgr

    abrir = asyncio.Event()

    async def abrindo_os_perfis():
        await abrir.wait()

    async def para_sempre(*_):
        await asyncio.Event().wait()

    monkeypatch.setattr(atualizacao, "_repetindo", False)
    monkeypatch.setattr(atualizacao, "PRIMEIRA", 3600.0)
    monkeypatch.setattr(browser_mgr, "auto_launch_all", abrindo_os_perfis)
    monkeypatch.setattr(browser_mgr.emprestimo, "repetir_reenvio", para_sempre)
    monkeypatch.setattr(aquecimento_agenda, "repetir", para_sempre)
    monkeypatch.setattr(browser_mgr, "_auto_launch_task", None)
    tarefa = asyncio.create_task(browser_mgr.ao_iniciar())
    browser_mgr._auto_launch_task = tarefa
    try:
        await asyncio.sleep(0.05)
        assert "início" in atualizacao.motivo_de_espera()
        abrir.set()
        await asyncio.sleep(0.2)
        assert not tarefa.done()
        assert atualizacao.motivo_de_espera() is None
    finally:
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)
