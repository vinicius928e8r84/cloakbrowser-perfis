from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from backend import database as db
from backend import emprestimo, emprestimo_routes, encerramento
from backend.pasta_servidor import PastaServidor
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal
from backend.tests.apoio_servidor import escrever
from backend.tests.apoio_macs import PERFIL, Macs, ReposFalsos, abrir, arvore
from backend.tests.test_emprestimo import _gerente as _gerente_simulado

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows")


def _gerente(monkeypatch, tmp_path: Path):
    from backend import browser_manager

    monkeypatch.setattr(browser_manager, "pode_abrir", AsyncMock())
    return _gerente_simulado(monkeypatch, tmp_path)


@pytest.fixture()
def repos():
    return ReposFalsos()


@pytest.fixture()
def macs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repos: ReposFalsos):
    return Macs(tmp_path, monkeypatch, repos)


@pytest.fixture()
def macs_com_restic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.servidor_restic import Restic, localizar_restic

    transporte = TransporteLocal(tmp_path / "pasta-do-servidor")
    restic = Restic(localizar_restic(), "senha-de-teste", transporte.opcoes_restic(), tmp_path / "cache-restic")
    macs = Macs(tmp_path, monkeypatch, restic)
    macs.transporte = transporte
    return macs


def versoes_no_servidor(macs: Macs) -> list[dict]:
    return PastaServidor(macs.transporte, macs.restic).versoes(PERFIL)


def cortar_o_primeiro_backup_no_meio(servidor: Path):
    cortou = []

    def executar(comando, **opcoes):
        if "backup" not in comando or cortou:
            return subprocess.run(comando, **opcoes)
        cortou.append(True)
        processo = subprocess.Popen(
            comando, env=opcoes["env"], cwd=opcoes["cwd"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        limite = time.monotonic() + 30
        while not [a for a in servidor.rglob("data/*/*") if a.is_file()] and time.monotonic() < limite:
            time.sleep(0.002)
        os.kill(processo.pid, signal.SIGSTOP)
        processo.kill()
        saida, erro = processo.communicate()
        return subprocess.CompletedProcess(comando, processo.returncode, saida, erro)

    return executar


async def test_envio_cortado_no_meio_segura_a_trava_nao_vira_versao_e_o_reenvio_funciona_na_volta(
    macs_com_restic: Macs,
):
    macs = macs_com_restic.entrar("Mac A")
    macs.restic._executar = cortar_o_primeiro_backup_no_meio(macs.servidor)
    em = emprestimo.Emprestimo()
    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"so-aqui", "Cache/lixo": b"x", "Default/Grande": os.urandom(100 * 1024 * 1024)})

    await em.enviar_e_soltar(PERFIL)

    assert em.estado()["pendentes"] == [PERFIL]
    assert macs.trava().mac == "Mac A"
    assert versoes_no_servidor(macs) == []
    assert (macs.raiz / "Default/Cookies").read_bytes() == b"so-aqui"

    await em.varrer()

    assert em.estado()["pendentes"] == []
    assert macs.trava() is None
    assert len(versoes_no_servidor(macs)) == 1
    assert (macs.raiz / "Default/Cookies").read_bytes() == b"so-aqui"
    assert db.get_profile(PERFIL) is not None
    macs.entrar("Mac B")
    escrever(macs.raiz, {"velho": b"sobra"})
    await abrir(emprestimo.Emprestimo())
    assert sorted(arvore(macs.raiz)) == ["Default/Cookies", "Default/Grande"]


async def test_envio_que_falha_aparece_como_pendente_e_o_mac_pode_reabrir(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"so-aqui"})
    repos.falhar_ao_enviar = True

    await em.enviar_e_soltar(PERFIL)

    assert em.estado()["pendentes"] == [PERFIL]
    assert macs.trava().mac == "Mac A"
    await abrir(em)
    assert em.estado()["pendentes"] == []
    repos.falhar_ao_enviar = False
    await em.enviar_e_soltar(PERFIL)
    assert em.estado()["pendentes"] == []
    assert macs.trava() is None


async def test_reabrir_um_perfil_pendente_nao_precisa_do_servidor(macs: Macs, repos: ReposFalsos, monkeypatch):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)
    monkeypatch.setattr(PastaServidor, "pegar_trava", lambda self, *a: (_ for _ in ()).throw(ErroDeTransporte("fora")))

    await abrir(em)

    assert em.estado()["pendentes"] == []


async def test_perfil_que_nunca_foi_enviado_nao_abre_sem_servidor(macs: Macs, monkeypatch):
    macs.entrar("Mac A")
    monkeypatch.setattr(PastaServidor, "pegar_trava", lambda self, *a: (_ for _ in ()).throw(ErroDeTransporte("fora")))

    with pytest.raises(HTTPException) as erro:
        await abrir(emprestimo.Emprestimo())

    assert erro.value.status_code == 502


async def test_o_reenvio_sozinho_so_roda_quando_o_servidor_volta(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)

    await em.varrer()
    assert em.estado()["pendentes"] == [PERFIL]
    assert macs.trava().mac == "Mac A"

    repos.falhar_ao_enviar = False
    await em.varrer()
    assert em.estado()["pendentes"] == []
    assert macs.trava() is None


async def test_repetir_reenvio_tenta_de_novo_a_cada_intervalo(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)
    repos.falhar_ao_enviar = False

    tarefa = asyncio.create_task(em.repetir_reenvio(intervalo=0.05))
    for _ in range(100):
        if macs.trava() is None:
            break
        await asyncio.sleep(0.05)
    tarefa.cancel()

    assert macs.trava() is None
    assert em.estado()["pendentes"] == []


async def test_soltar_que_falha_depois_de_enviar_nao_envia_de_novo(macs: Macs, repos: ReposFalsos, monkeypatch):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"v1"})
    solta = PastaServidor.soltar_trava

    def cai(self, *args):
        raise ErroDeTransporte("caiu")

    monkeypatch.setattr(PastaServidor, "soltar_trava", cai)
    await em.enviar_e_soltar(PERFIL)
    monkeypatch.setattr(PastaServidor, "soltar_trava", solta)
    escrever(macs.raiz, {"Default/Cookies": b"mudou-depois"})

    await em.varrer()

    assert macs.trava() is None
    assert sum(len(v) for v in repos.repositorios.values()) == 1


async def test_reabrir_um_perfil_que_so_soltava_a_trava_envia_de_novo_ao_fechar(macs: Macs, repos: ReposFalsos, monkeypatch):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    solta = PastaServidor.soltar_trava
    monkeypatch.setattr(PastaServidor, "soltar_trava", lambda self, *a: (_ for _ in ()).throw(ErroDeTransporte("x")))
    await em.enviar_e_soltar(PERFIL)
    monkeypatch.setattr(PastaServidor, "soltar_trava", solta)

    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"novo"})
    await em.enviar_e_soltar(PERFIL)

    assert macs.trava() is None
    ultima = next(iter(repos.repositorios.values()))[-1]["arquivos"]
    assert ultima[f"profiles/{PERFIL}/Default/Cookies"] == b"novo"


async def test_nao_abre_enquanto_o_manager_envia_o_perfil(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)
    em._reenviando.add(PERFIL)

    with pytest.raises(HTTPException) as erro:
        await abrir(em)

    assert erro.value.detail == emprestimo.ENVIANDO_AGORA


async def test_manager_reiniciado_com_envio_pendente_envia_e_solta_no_inicio(
    macs: Macs, repos: ReposFalsos, monkeypatch, tmp_path: Path
):
    macs.entrar("Mac A")
    antes_da_queda = emprestimo.Emprestimo()
    await abrir(antes_da_queda)
    escrever(macs.raiz, {"Default/Cookies": b"feito-antes-da-queda"})
    gerente, _, abrir_navegador = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()

    await gerente.auto_launch_all()

    assert macs.trava() is None
    assert gerente.emprestimo.estado()["pendentes"] == []
    abrir_navegador.assert_not_awaited()
    macs.entrar("Mac B")
    await abrir(emprestimo.Emprestimo())
    assert arvore(macs.raiz) == {"Default/Cookies": b"feito-antes-da-queda"}


async def test_abrir_sozinho_com_o_perfil_travado_pelo_outro_nao_abre_e_avisa(macs: Macs, monkeypatch, tmp_path: Path):
    macs.entrar("Mac do escritório")
    await abrir(emprestimo.Emprestimo())
    macs.entrar("Mac de casa")
    db.update_profile(PERFIL, auto_launch=True, name="Loja BR 07")
    gerente, _, abrir_navegador = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()

    await gerente.auto_launch_all()

    abrir_navegador.assert_not_awaited()
    assert gerente.emprestimo.estado()["avisos"] == ["Não abri Loja BR 07: está com Mac do escritório."]
    assert macs.trava().mac == "Mac do escritório"
    assert not gerente.is_active(PERFIL)


async def test_abrir_sozinho_passa_pelo_emprestimo_e_abre_o_perfil_livre(macs: Macs, monkeypatch, tmp_path: Path):
    macs.entrar("Mac A")
    db.update_profile(PERFIL, auto_launch=True)
    gerente, _, abrir_navegador = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()

    await gerente.auto_launch_all()

    abrir_navegador.assert_awaited_once()
    assert macs.trava().mac == "Mac A"
    assert gerente.emprestimo.estado()["avisos"] == []


async def test_fechar_o_manager_fecha_os_perfis_mostra_quantos_envia_e_so_entao_sai(
    macs: Macs, repos: ReposFalsos, monkeypatch, tmp_path: Path
):
    macs.entrar("Mac A")
    gerente, context, _ = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()
    vistos: list = []
    saiu: list = []
    context.close = AsyncMock(side_effect=lambda: vistos.append("fechou"))
    await gerente.launch(db.get_profile(PERFIL))
    escrever(macs.raiz, {"Default/Cookies": b"aberto"})
    repos.antes_de_enviar = lambda: vistos.append((gerente.emprestimo.estado()["encerrando"], saiu[:], macs.trava()))

    enviando = encerramento.iniciar(gerente, lambda: saiu.append(True))
    assert enviando == 1
    assert saiu == []
    for _ in range(100):
        if saiu:
            break
        await asyncio.sleep(0.05)

    assert vistos[0] == "fechou"
    assert vistos[1][0] == {"enviando": 1} and vistos[1][1] == [] and vistos[1][2].mac == "Mac A"
    assert saiu == [True]
    assert macs.trava() is None
    assert next(iter(repos.repositorios.values()))[-1]["arquivos"][f"profiles/{PERFIL}/Default/Cookies"] == b"aberto"


async def test_fechar_o_manager_desligado_sai_na_hora_como_sempre(macs: Macs, monkeypatch, tmp_path: Path):
    macs.entrar("Mac A", ligado=False)
    gerente, _, _ = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()
    await gerente.launch(db.get_profile(PERFIL))
    saiu: list = []

    assert encerramento.iniciar(gerente, lambda: saiu.append(True)) == 0

    assert saiu == [True]
    assert gerente.emprestimo.estado()["encerrando"] is None


async def test_fechar_o_manager_sem_perfil_aberto_sai_na_hora(macs: Macs, monkeypatch, tmp_path: Path):
    macs.entrar("Mac A")
    gerente, _, _ = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo = emprestimo.Emprestimo()
    saiu: list = []

    assert encerramento.iniciar(gerente, lambda: saiu.append(True)) == 0

    assert saiu == [True]
    assert gerente.emprestimo.estado()["encerrando"] is None


async def test_enviar_agora_envia_solta_e_recusa_o_que_nao_esta_pendente(macs: Macs, repos: ReposFalsos, monkeypatch):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    monkeypatch.setattr(emprestimo_routes.browser_mgr, "emprestimo", em)
    await abrir(em)
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)

    with pytest.raises(HTTPException) as ainda_fora:
        await emprestimo_routes.enviar_agora(PERFIL)
    assert ainda_fora.value.detail == emprestimo.NAO_ENVIOU
    assert macs.trava().mac == "Mac A"

    repos.falhar_ao_enviar = False
    assert await emprestimo_routes.enviar_agora(PERFIL) == {"enviado": True}
    assert macs.trava() is None
    assert (await emprestimo_routes.ler_estado_do_emprestimo())["pendentes"] == []
    with pytest.raises(HTTPException) as nada:
        await emprestimo_routes.enviar_agora(PERFIL)
    assert nada.value.status_code == 409


async def test_desligado_nada_aparece_como_pendente(macs: Macs):
    macs.entrar("Mac A", ligado=False)
    em = emprestimo.Emprestimo()

    assert em.estado() == {"pendentes": [], "enviando": [], "encerrando": None, "avisos": []}


async def test_reenvio_depois_de_reiniciar_usa_a_trava_gravada_e_solta_a_propria(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    antes_da_queda = emprestimo.Emprestimo()
    await abrir(antes_da_queda)
    repos.falhar_ao_enviar = True
    await antes_da_queda.enviar_e_soltar(PERFIL)
    repos.falhar_ao_enviar = False
    depois_da_queda = emprestimo.Emprestimo()

    await depois_da_queda.varrer()

    assert macs.trava() is None
    ultima = next(iter(repos.repositorios.values()))[-1]
    assert "separada" not in ultima["tags"]


async def test_reenvio_com_a_trava_forcada_pelo_outro_vira_versao_separada_e_nao_mexe_na_trava_dele(
    macs: Macs, repos: ReposFalsos
):
    macs.entrar("Mac A")
    em_a = emprestimo.Emprestimo()
    await abrir(em_a)
    minha = macs.trava()
    repos.falhar_ao_enviar = True
    await em_a.enviar_e_soltar(PERFIL)
    repos.falhar_ao_enviar = False
    macs.entrar("Mac B")
    PastaServidor(macs.transporte, None).forcar_liberacao(PERFIL, "Mac B", minha)
    await abrir(emprestimo.Emprestimo())
    trava_de_b = macs.trava()
    macs.entrar("Mac A")

    await emprestimo.Emprestimo().varrer()

    assert macs.trava() == trava_de_b
    [versao] = next(iter(repos.repositorios.values()))
    assert "separada" in versao["tags"]
    assert emprestimo.Emprestimo().estado()["pendentes"] == []
