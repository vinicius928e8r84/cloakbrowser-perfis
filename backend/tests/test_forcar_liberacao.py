from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import emprestimo, liberacao, servidor_routes
from backend import database as db
from backend.browser_instance import browser_mgr
from backend.servidor_transporte import ErroDeTransporte
from backend.tests.apoio_macs import PERFIL, Macs, ReposFalsos, abrir, arvore
from backend.tests.apoio_servidor import escrever

AGORA = datetime(2026, 12, 1, 12, 0).astimezone()


@pytest.fixture(autouse=True)
def relogio(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(liberacao, "agora", lambda: AGORA)


class Dois:
    def __init__(self, macs: Macs, mp: pytest.MonkeyPatch, client: TestClient, repos: ReposFalsos):
        self.macs, self.mp, self.client, self.repos = macs, mp, client, repos
        self.managers = {"Mac A": emprestimo.Emprestimo(), "Mac B": emprestimo.Emprestimo()}

    def como(self, nome: str) -> emprestimo.Emprestimo:
        self.macs.entrar(nome)
        self.mp.setattr(browser_mgr, "emprestimo", self.managers[nome])
        return self.managers[nome]

    def trava_gravada(self):
        trava = self.macs.trava()
        return {"mac": trava.mac, "desde": trava.desde} if trava else None

    def forcar(self, trava: dict | None = None):
        trava = trava or self.trava_gravada()
        return self.client.post(f"/api/profiles/{PERFIL}/forcar-liberacao", json=trava)

    def uso(self) -> dict:
        resposta = self.client.get(f"/api/profiles/{PERFIL}/uso")
        assert resposta.status_code == 200, resposta.text
        return resposta.json()

    def versoes(self) -> int:
        return sum(len(v) for v in self.repos.repositorios.values())


@pytest.fixture()
def dois(macs: Macs, repos: ReposFalsos, app_client: TestClient, monkeypatch: pytest.MonkeyPatch):
    return Dois(macs, monkeypatch, app_client, repos)


async def a_abre_e_trabalha(dois: Dois, dados: bytes = b"feito-no-A") -> emprestimo.Emprestimo:
    em_a = dois.como("Mac A")
    await abrir(em_a)
    escrever(dois.macs.raiz, {"Default/Cookies": dados})
    db.update_profile(PERFIL, notes="anotado no A")
    return em_a


async def test_forcar_guarda_a_trava_antiga_e_libera(dois: Dois):
    await a_abre_e_trabalha(dois)
    antiga = dois.trava_gravada()
    dois.como("Mac B")

    resposta = dois.forcar()

    assert resposta.status_code == 200
    assert dois.macs.trava() is None
    pasta = f"perfis/{PERFIL}/travas-antigas"
    [nome] = dois.macs.transporte.listar(pasta)
    guardada = json.loads(dois.macs.transporte.ler(f"{pasta}/{nome}"))
    assert guardada["trava"] == antiga
    assert guardada["forcada_por"] == "Mac B"


async def test_forcar_recusa_se_a_trava_mudou_enquanto_a_pessoa_decidia(dois: Dois):
    await a_abre_e_trabalha(dois)
    dois.como("Mac B")

    resposta = dois.forcar({"mac": "Mac A", "desde": "2020-01-01T00:00:00+00:00"})

    assert resposta.status_code == 409
    assert "mudou" in resposta.json()["detail"]
    assert dois.macs.trava().mac == "Mac A"


async def test_forcar_um_perfil_livre_diz_que_a_trava_mudou(dois: Dois):
    dois.como("Mac B")

    resposta = dois.forcar({"mac": "Mac A", "desde": "2020-01-01T00:00:00+00:00"})

    assert resposta.status_code == 409


async def test_o_mac_que_esta_com_o_perfil_nao_forca_a_propria_trava(dois: Dois):
    await a_abre_e_trabalha(dois)

    resposta = dois.forcar()

    assert resposta.status_code == 409
    assert dois.macs.trava().mac == "Mac A"


async def test_desligado_forcar_nao_fala_com_o_servidor(dois: Dois, monkeypatch: pytest.MonkeyPatch):
    dois.macs.entrar("Mac B", ligado=False)
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: pytest.fail("falou com o servidor"))

    resposta = dois.forcar({"mac": "Mac A", "desde": "x"})

    assert resposta.status_code == 409
    assert "desligado" in resposta.json()["detail"]
    assert dois.uso() == {"ligado": False, "trava": None, "perdida": None, "separadas": []}


async def test_a_ve_o_aviso_enquanto_o_navegador_segue_aberto(dois: Dois):
    await a_abre_e_trabalha(dois)
    assert dois.uso()["perdida"] is None
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    quando = datetime(2026, 12, 1, 9, 10).astimezone()
    pasta = f"perfis/{PERFIL}/travas-antigas"
    [nome] = dois.macs.transporte.listar(pasta)
    registro = json.loads(dois.macs.transporte.ler(f"{pasta}/{nome}"))
    registro["quando"] = quando.isoformat()
    dois.macs.transporte.gravar(f"{pasta}/{nome}", json.dumps(registro).encode())

    perdida = dois.uso()["perdida"]

    assert perdida["por"] == "Mac B"
    assert perdida["mensagem"] == (
        "A trava deste perfil foi liberada à força por Mac B às 9:10. "
        "Ao fechar, o que você fizer vira uma versão separada."
    )


async def test_a_fecha_depois_de_forcado_e_vira_versao_separada_sem_mexer_na_trava(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    em_b = dois.como("Mac B")
    dois.forcar()
    await abrir(em_b)
    trava_de_b = dois.trava_gravada()
    dois.como("Mac A")

    await em_a.enviar_e_soltar(PERFIL)

    assert dois.trava_gravada() == trava_de_b
    [versao] = dois.repos.repositorios[next(iter(dois.repos.repositorios))]
    assert "separada" in versao["tags"]
    assert versao["arquivos"][f"profiles/{PERFIL}/Default/Cookies"] == b"feito-no-A"


async def test_a_fecha_com_a_trava_livre_e_ela_continua_livre(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")

    await em_a.enviar_e_soltar(PERFIL)

    assert dois.macs.trava() is None
    assert len(dois.uso()["separadas"]) == 1


async def test_a_versao_separada_nao_vira_a_mais_nova_para_quem_abre(dois: Dois):
    em_a = await a_abre_e_trabalha(dois, b"v1")
    await em_a.enviar_e_soltar(PERFIL)
    em_a = await a_abre_e_trabalha(dois, b"v2-do-A")
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)

    em_b = dois.como("Mac B")
    await abrir(em_b)

    assert arvore(dois.macs.raiz) == {"Default/Cookies": b"v1"}


async def test_dois_managers_b_forca_a_fecha_e_b_usa_a_versao_separada(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    escrever(dois.macs.raiz, {"Cache/lixo": b"x"})
    em_b = dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    dois.como("Mac B")
    versoes_antes = dois.versoes()

    separadas = dois.uso()["separadas"]
    assert len(separadas) == 1
    assert separadas[0]["mac"] == "Mac A"
    assert separadas[0]["mensagem"].startswith("Há uma versão separada, de Mac A, de ")
    usar = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separadas[0]['versao']}/usar")
    perfil_b = await abrir(em_b)

    assert usar.status_code == 200, usar.text
    assert dois.uso()["separadas"] == []
    assert arvore(dois.macs.raiz) == {"Default/Cookies": b"feito-no-A"}
    assert perfil_b["notes"] == "anotado no A"
    assert dois.versoes() == versoes_antes + 1
    assert dois.macs.trava().mac == "Mac B"
    assert any(f"usou:{separadas[0]['versao']}" in v["tags"] for v in next(iter(dois.repos.repositorios.values())))


async def test_usar_a_versao_separada_deixa_a_anterior_e_a_separada_no_servidor(dois: Dois):
    em_a = await a_abre_e_trabalha(dois, b"v1")
    await em_a.enviar_e_soltar(PERFIL)
    em_a = await a_abre_e_trabalha(dois, b"v2-do-A")
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    dois.como("Mac B")
    antes = {v["versao"] for v in next(iter(dois.repos.repositorios.values()))}
    separada = dois.uso()["separadas"][0]["versao"]

    dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/usar")

    depois = {v["versao"] for v in next(iter(dois.repos.repositorios.values()))}
    assert antes < depois
    assert dois.macs.trava() is None
    assert len(dois.macs.transporte.listar(f"perfis/{PERFIL}/travas-antigas")) == 1


async def test_deixar_como_esta_some_o_aviso_e_nada_e_apagado(dois: Dois):
    em_a = await a_abre_e_trabalha(dois, b"v1")
    await em_a.enviar_e_soltar(PERFIL)
    em_a = await a_abre_e_trabalha(dois, b"v2-do-A")
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    em_b = dois.como("Mac B")
    antes = dois.versoes()
    separada = dois.uso()["separadas"][0]["versao"]

    deixar = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/deixar")
    await abrir(em_b)

    assert deixar.status_code == 200
    assert dois.uso()["separadas"] == []
    assert dois.versoes() == antes
    assert arvore(dois.macs.raiz) == {"Default/Cookies": b"v1"}
    dois.como("Mac A")
    assert dois.uso()["separadas"] == []


async def test_usar_recusa_com_o_perfil_com_outro_mac(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    dois.como("Mac B")
    separada = dois.uso()["separadas"][0]["versao"]
    await abrir(dois.como("Mac A"))
    dois.como("Mac B")

    resposta = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/usar")

    assert resposta.status_code == 409
    assert "Mac A" in resposta.json()["detail"]
    assert len(dois.uso()["separadas"]) == 1


async def test_usar_recusa_com_o_perfil_aberto_neste_mac(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    em_b = dois.como("Mac B")
    separada = dois.uso()["separadas"][0]["versao"]
    await abrir(em_b)

    resposta = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/usar")

    assert resposta.status_code == 409
    assert "aberto" in resposta.json()["detail"]


async def test_usar_recusa_se_este_mac_tem_mudancas_nao_enviadas(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    em_b = dois.como("Mac B")
    separada = dois.uso()["separadas"][0]["versao"]
    await abrir(em_b)
    escrever(dois.macs.raiz, {"Default/Cookies": b"so-no-B"})
    dois.repos.falhar_ao_enviar = True
    await em_b.enviar_e_soltar(PERFIL)
    dois.repos.falhar_ao_enviar = False

    resposta = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/usar")

    assert resposta.status_code == 409
    assert "não enviadas" in resposta.json()["detail"]
    assert arvore(dois.macs.raiz) == {"Default/Cookies": b"so-no-B"}


async def test_usar_que_cai_no_meio_do_download_faz_o_proximo_abrir_baixar_de_novo(dois: Dois):
    em_a = await a_abre_e_trabalha(dois, b"v1")
    await em_a.enviar_e_soltar(PERFIL)
    em_a = await a_abre_e_trabalha(dois, b"v2-do-A")
    dois.como("Mac B")
    dois.forcar()
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    em_b = dois.como("Mac B")
    await abrir(em_b)
    await em_b.enviar_e_soltar(PERFIL)
    separada = dois.uso()["separadas"][0]["versao"]

    def cair():
        dois.repos.durante = None
        escrever(dois.macs.raiz, {"Default/Cookies": b"pela-metade"})
        raise ErroDeTransporte("caiu no meio")

    dois.repos.durante = cair
    usar = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada}/usar")
    await abrir(em_b)

    assert usar.status_code == 502
    assert arvore(dois.macs.raiz) == {"Default/Cookies": b"v1"}
    assert len(dois.uso()["separadas"]) == 1


async def test_uma_versao_que_nao_e_separada_nao_pode_ser_usada(dois: Dois):
    em_a = await a_abre_e_trabalha(dois)
    await em_a.enviar_e_soltar(PERFIL)
    normal = next(iter(dois.repos.repositorios.values()))[0]["versao"]

    usar = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{normal}/usar")
    deixar = dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{normal}/deixar")

    assert usar.status_code == 404
    assert deixar.status_code == 404
    assert dois.macs.trava() is None


async def test_a_lista_mostra_quem_esta_com_o_perfil_e_ha_quanto_tempo(dois: Dois):
    await a_abre_e_trabalha(dois)
    desde = (AGORA - timedelta(hours=2)).replace(hour=10, minute=0)
    dois.macs.transporte.gravar(
        f"perfis/{PERFIL}/trava/dono.json", json.dumps({"mac": "Mac A", "desde": desde.isoformat()}).encode()
    )
    dois.como("Mac B")

    trava = dois.uso()["trava"]

    assert trava == {
        "mac": "Mac A",
        "desde": desde.isoformat(),
        "deste_mac": False,
        "mensagem": "Com Mac A desde 10:00 (há 2 h)",
    }
    dois.como("Mac A")
    assert dois.uso()["trava"]["deste_mac"] is True


@pytest.mark.skipif(sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows")
async def test_dois_managers_com_o_restic_de_verdade(
    tmp_path: Path, app_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    from backend.pasta_servidor import PastaServidor
    from backend.servidor_restic import Restic, localizar_restic
    from backend.servidor_transporte import TransporteLocal

    (tmp_path / "srv").mkdir()
    transporte = TransporteLocal(tmp_path / "srv")
    restic = Restic(localizar_restic(), "senha-de-teste", transporte.opcoes_restic(), tmp_path / "cache-restic")
    macs = Macs(tmp_path, monkeypatch, restic)
    macs.transporte = transporte
    dois = Dois(macs, monkeypatch, app_client, ReposFalsos())

    em_a = dois.como("Mac A")
    await abrir(em_a)
    escrever(macs.raiz, {"Default/Cookies": b"feito-no-A", "Cache/lixo": b"x"})
    dois.como("Mac B")
    assert dois.forcar().status_code == 200
    dois.como("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    em_b = dois.como("Mac B")
    pasta = PastaServidor(transporte, restic)
    [separada] = dois.uso()["separadas"]
    assert pasta.versoes_normais(PERFIL) == []

    assert dois.client.post(f"/api/profiles/{PERFIL}/versoes-separadas/{separada['versao']}/usar").status_code == 200
    await abrir(em_b)

    assert arvore(macs.raiz) == {"Default/Cookies": b"feito-no-A"}
    assert len(pasta.versoes(PERFIL)) == 2
    assert len(pasta.versoes_normais(PERFIL)) == 1
    assert dois.uso()["separadas"] == []
    assert macs.trava().mac == "Mac B"
