import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import saude_conexao as rede
from backend.diagnostics import redact_proxy
from backend.validar_proxy import validar

PROXY = "http://proxy.test:8080"
IP = "192.0.2.1"
OUTRO = "192.0.2.2"
PAGINA = f"""Your IP addresses
{IP}
IPv6 test not reachable
WebRTC detection
{OUTRO}
DNS Address - 2 servers detected
"""


@pytest.fixture
def relogio(monkeypatch):
    segundos = [0]

    async def avancar(tempo):
        segundos[0] += tempo

    async def chamar(funcao, proxy):
        return funcao(proxy)

    monkeypatch.setattr(rede, "monotonic", lambda: segundos[0])
    monkeypatch.setattr(rede, "time", lambda: segundos[0])
    monkeypatch.setattr(rede, "asyncio", SimpleNamespace(
        create_task=asyncio.create_task, wait_for=asyncio.wait_for, to_thread=chamar,
        sleep=avancar, gather=asyncio.gather,
    ))
    return segundos


@pytest.mark.asyncio
@pytest.mark.parametrize("minutos", [15, 60, 360, 1440])
async def test_duracao_do_inicio_ao_fim(monkeypatch, relogio, minutos):
    def medir(proxy):
        assert proxy == PROXY
        relogio[0] += 0.25
        return {"ok": True, "ip": IP, "latency_ms": 250}

    monkeypatch.setattr(rede, "consultar", medir)
    monitor = rede.Monitor(PROXY)
    assert monitor.iniciar(minutos)
    assert not monitor.iniciar(15)
    await monitor.tarefa
    resultado = monitor.resumo()
    assert resultado["amostras"] == minutos + 1
    assert len(resultado["historico"]) == min(30, minutos + 1)
    assert resultado["historico"][0]["ms"] == 250
    assert resultado["segundos"] == minutos * 60
    assert not resultado["ativo"]
    assert resultado["falhas"] == resultado["trocas"] == resultado["lacunas"] == 0


@pytest.mark.asyncio
async def test_quatro_perfis_simultaneos_sem_misturar_historico(monkeypatch):
    perfis = [rede.Monitor(f"http://perfil{i}.test:8080") for i in range(4)]
    saidas = {p.proxy: f"192.0.2.{i}" for i, p in enumerate(perfis, 1)}

    async def esperar(_):
        await asyncio.Event().wait()

    monkeypatch.setattr(rede, "asyncio", SimpleNamespace(
        create_task=asyncio.create_task, wait_for=asyncio.wait_for, to_thread=asyncio.to_thread,
        sleep=esperar, gather=asyncio.gather,
    ))
    monkeypatch.setattr(rede, "consultar", lambda p: {"ok": True, "ip": saidas[p]})
    for p in perfis:
        assert p.iniciar(15)
    async with asyncio.timeout(5):
        while not all(p.historico for p in perfis):
            await asyncio.sleep(0.01)
    for i, p in enumerate(perfis):
        assert p.inicial == saidas[p.proxy]
        p.registrar({"ok": False})
        p.registrar({"ok": True, "ip": saidas[p.proxy]})
        assert p.historico[-1]["evento"] == "retorno"
        p.registrar({"ok": True, "ip": "192.0.2.9"})
        assert p.trocas == p.falhas == 1
        await p.parar()
        assert not p.ativo and all(outro.ativo for outro in perfis[i + 1:])


@pytest.mark.asyncio
async def test_suspensao_e_erro_sem_expor_credenciais(monkeypatch, relogio):
    def falhar(_):
        raise RuntimeError("privado")

    async def suspender(_):
        relogio[0] += 900

    monkeypatch.setattr(rede, "consultar", falhar)
    monkeypatch.setattr(rede.asyncio, "sleep", suspender)
    m = rede.Monitor(PROXY)
    assert m.iniciar(15)
    await m.tarefa
    assert m.falhas == 2 and m.lacunas == 14
    assert "privado" not in str(m.resumo()) + repr(m)
    assert m.iniciar(60)
    await m.parar()
    assert not m.ativo and not m.historico and not m.falhas


def test_sem_proxy_e_sem_credenciais_nos_erros():
    assert not rede.Monitor().iniciar(15)
    from urllib.parse import urlsplit

    usuario = urlsplit(PROXY)._replace(netloc="exemplo:privado@proxy.test")
    for url in [usuario.geturl(), "socks5://proxy.test:8080:teste:privado", "teste:privado"]:
        assert "privado" not in redact_proxy(url)
    for url in [usuario.geturl(), "http://host:privado", "privado://host:1"]:
        with pytest.raises(ValueError) as erro:
            validar(url)
        assert "privado" not in str(erro.value)


def test_apenas_dados_reconhecidos_da_pagina():
    assert rede.ler_resultado("Carregando") is None
    leitura = rede.ler_resultado(PAGINA + "privado")
    assert leitura["ips"] == [IP] and leitura["webrtc"] == [OUTRO]
    assert leitura["dns"] == 2 and leitura["ipv6"] == "indisponivel"
    assert "privado" not in str(leitura)
    alternativo = PAGINA.replace("DNS Address", "DNS detection") + "192.0.2.4 192.0.2.5 fe80::1%privado"
    dados = rede.ler_resultado(alternativo + " Torrent Address detection 192.0.2.6")
    assert dados["resolvedores"] == ["192.0.2.4", "192.0.2.5"]
    assert dados["webrtc"] == [OUTRO]
    ipv6 = rede.ler_resultado(PAGINA.replace("IPv6 test not reachable", "2001:db8::1"))
    assert ipv6["ipv6"] == "presente"


def test_api_apenas_perfil_aberto_e_aba_exata(app_client, sample_profile, monkeypatch):
    from backend import main
    from backend.browser_manager import RunningProfile

    pid = sample_profile["id"]
    url = f"/api/profiles/{pid}/saude"
    assert app_client.get(url).status_code == 409
    aba = MagicMock(url="https://ipleak.net.exemplo.test/")
    aba.locator.return_value.inner_text = AsyncMock(return_value=PAGINA)
    contexto = SimpleNamespace(pages=[aba])
    sessao = RunningProfile(pid, contexto, 1, saude=rede.Monitor(PROXY))
    monkeypatch.setitem(main.browser_mgr.running, pid, sessao)
    monkeypatch.setattr(rede, "consultar", lambda _: {"ok": True, "ip": IP})
    assert app_client.post(url, json={"acao": "ler"}).status_code == 409
    aba.locator.assert_not_called()
    aba.url = "https://ipleak.net/"
    assert app_client.post(url, json={"acao": "iniciar", "minutos": 2}).status_code == 422
    assert app_client.post(url, json={"acao": "iniciar"}).json()["ativo"]
    assert app_client.post(url, json={"acao": "iniciar"}).status_code == 409
    assert app_client.post(url, json={"acao": "ler"}).json()["leitura"]["ips"] == [IP]
    aba.goto.assert_not_called()
    assert not app_client.post(url, json={"acao": "parar"}).json()["ativo"]
    resposta = app_client.get(url)
    assert resposta.headers["cache-control"] == "no-store"
    assert "privado" not in resposta.text


@pytest.mark.asyncio
async def test_fechar_sessao_cancela_monitor_em_andamento(monkeypatch):
    from backend.browser_manager import BrowserManager, RunningProfile

    gerente = BrowserManager()
    monkeypatch.setattr(gerente.emprestimo, "enviar_e_soltar", AsyncMock())
    monkeypatch.setattr(gerente, "_close_context", AsyncMock())
    monkeypatch.setattr(rede, "consultar", lambda _: {"ok": True, "ip": IP})
    sessao = RunningProfile("simulacao", MagicMock(), 1, saude=rede.Monitor(PROXY))
    gerente.running[sessao.profile_id] = sessao
    assert sessao.saude.iniciar(60)
    await gerente._on_browser_closed(sessao)
    assert not sessao.saude.ativo
    assert sessao.profile_id not in gerente.running
    assert sessao.saude.tarefa.cancelled()


@pytest.mark.asyncio
async def test_nao_le_aba_duplicada_ou_que_mudou_de_pagina():
    aba = MagicMock(url="https://ipleak.net/")

    async def navegar(**kwargs):
        aba.url = "https://example.org/"
        return PAGINA

    aba.locator.return_value.inner_text = AsyncMock(side_effect=navegar)
    assert await rede.ler_aba(SimpleNamespace(pages=[aba, aba])) is None
    aba.locator.assert_not_called()
    assert await rede.ler_aba(SimpleNamespace(pages=[aba])) is None
