import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import servidor_routes
from backend.pasta_servidor import PastaServidor, TravaOcupada
from backend.servidor_transporte import TransporteLocal

from .apoio_crm import criar_pessoa, criar_primeiro_admin, entrar
from .apoio_servidor import criar_perfil_com_arquivos, escrever, ler_arvore

ID_QUALQUER = "11111111-2222-3333-4444-555555555555"


def test_configuracao_do_tailscale_exige_admin_na_sessao(app_client: TestClient):
    criar_primeiro_admin(app_client)
    pro = criar_pessoa(app_client, "Pro", "pro@exemplo.com", "admin")
    assert app_client.get("/api/servidor").status_code == 200

    assert entrar(app_client, pro["email"]).status_code == 200
    assert app_client.get("/api/servidor").status_code == 403
    assert app_client.put("/api/servidor", json={}).status_code == 403
    assert app_client.post("/api/servidor/testar-conexao").status_code == 403
    assert app_client.put("/api/compartilhamento", json={"ligado": True}).status_code == 403


def test_pegar_a_trava_duas_vezes_falha_na_segunda(
    app_client: TestClient, servidor_local: Path
):
    primeira = app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava")
    assert primeira.status_code == 200
    assert primeira.json()["mac"] == "Mac A"

    segunda = app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava")
    assert segunda.status_code == 409
    assert "Mac A" in segunda.json()["detail"]
    assert "em uso" in segunda.json()["detail"]


def test_a_trava_aparece_para_quem_consulta_e_some_ao_soltar(
    app_client: TestClient, servidor_local: Path
):
    assert app_client.get(f"/api/servidor/perfis/{ID_QUALQUER}/trava").json() == {"trava": None}

    app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava")
    trava = app_client.get(f"/api/servidor/perfis/{ID_QUALQUER}/trava").json()["trava"]
    assert trava["mac"] == "Mac A"
    assert trava["desde"]

    assert app_client.delete(f"/api/servidor/perfis/{ID_QUALQUER}/trava").status_code == 200
    assert app_client.get(f"/api/servidor/perfis/{ID_QUALQUER}/trava").json() == {"trava": None}
    assert app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava").status_code == 200


def test_outro_mac_nao_pega_nem_solta_a_trava_de_quem_chegou_antes(
    app_client: TestClient, servidor_local: Path, monkeypatch: pytest.MonkeyPatch
):
    app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava")
    monkeypatch.setattr(servidor_routes, "nome_deste_mac", lambda: "Mac B")

    pegar = app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/trava")
    soltar = app_client.delete(f"/api/servidor/perfis/{ID_QUALQUER}/trava")

    assert pegar.status_code == 409
    assert soltar.status_code == 409
    assert "Mac A" in soltar.json()["detail"]
    trava = app_client.get(f"/api/servidor/perfis/{ID_QUALQUER}/trava").json()["trava"]
    assert trava["mac"] == "Mac A"


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="o compartilhamento entre Macs não roda no Windows (ler o dono.json durante a troca dá PermissionError)",
)
def test_pedidos_no_mesmo_instante_so_um_ganha(tmp_path: Path):
    pasta = PastaServidor(TransporteLocal(tmp_path / "servidor"), None)

    def tentar(numero: int) -> bool:
        try:
            pasta.pegar_trava(ID_QUALQUER, f"Mac {numero}")
        except TravaOcupada:
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as grupo:
        resultados = list(grupo.map(tentar, range(8)))

    assert resultados.count(True) == 1


def test_enviar_e_baixar_uma_versao_devolve_os_mesmos_arquivos(
    app_client: TestClient, servidor_local: Path
):
    arquivos = {
        "Default/Cookies": bytes(range(256)) * 40,
        "Default/Preferences": b'{"aba": "aberta"}',
        "Default/Local Storage/leveldb/000003.log": b"historico de teste",
        "Local State": b"{}",
    }
    perfil_id, raiz = criar_perfil_com_arquivos(app_client, arquivos)

    enviado = app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes")
    baixado = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar")

    assert enviado.status_code == 200
    assert baixado.status_code == 200
    assert baixado.json()["versao"] == enviado.json()["versao"]
    assert ler_arvore(Path(baixado.json()["pasta"])) == arquivos
    assert ler_arvore(raiz) == arquivos


def test_o_que_o_navegador_recria_nao_viaja(app_client: TestClient, servidor_local: Path):
    viaja = {"Default/Cookies": b"cookies", "Default/Extensions/a/manifest.json": b"{}"}
    nao_viaja = {
        "SingletonLock": b"trava",
        "SingletonCookie": b"x",
        "SingletonSocket": b"y",
        "Default/Cache/f_000001": b"cache",
        "Default/Code Cache/js/a": b"cache de codigo",
        "Default/GPUCache/data_0": b"gpu",
        "last_screenshot.jpg": b"previa",
    }
    perfil_id, raiz = criar_perfil_com_arquivos(app_client, {**viaja, **nao_viaja})

    app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes")
    baixado = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar").json()

    assert ler_arvore(Path(baixado["pasta"])) == viaja
    assert ler_arvore(raiz) == {**viaja, **nao_viaja}


def test_baixar_traz_a_versao_mais_nova_e_as_antigas_ficam(
    app_client: TestClient, servidor_local: Path
):
    perfil_id, raiz = criar_perfil_com_arquivos(app_client, {"Default/Cookies": b"um"})
    primeira = app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes").json()["versao"]
    escrever(raiz, {"Default/Cookies": b"dois", "Default/Historico": b"novo"})
    segunda = app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes").json()["versao"]

    baixado = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar").json()

    assert primeira != segunda
    assert baixado["versao"] == segunda
    assert ler_arvore(Path(baixado["pasta"])) == {
        "Default/Cookies": b"dois",
        "Default/Historico": b"novo",
    }
    versoes = app_client.get(f"/api/servidor/perfis/{perfil_id}/versoes").json()["versoes"]
    assert [v["versao"] for v in versoes] == [primeira, segunda]


def test_baixar_sem_versao_no_servidor_diz_em_portugues(
    app_client: TestClient, servidor_local: Path
):
    perfil_id, _ = criar_perfil_com_arquivos(app_client, {"Local State": b"{}"})

    resposta = app_client.post(f"/api/servidor/perfis/{perfil_id}/baixar")

    assert resposta.status_code == 404
    assert "ainda não tem versão" in resposta.json()["detail"]


def test_perfil_que_nao_existe_nao_envia(app_client: TestClient, servidor_local: Path):
    resposta = app_client.post(f"/api/servidor/perfis/{ID_QUALQUER}/versoes")

    assert resposta.status_code == 404


@pytest.mark.parametrize("identificador", ["..x", "a.b", "x;y", "a b"])
def test_identificador_com_cara_de_caminho_e_recusado(
    app_client: TestClient, servidor_local: Path, identificador: str
):
    resposta = app_client.post(f"/api/servidor/perfis/{identificador}/trava")

    assert resposta.status_code in (400, 404)
    assert list(servidor_local.rglob("*")) == []


def test_sem_senha_do_restic_este_mac_ainda_nao_envia(
    app_client: TestClient, configuracoes_deste_mac: Path
):
    app_client.put("/api/servidor", json={"endereco": "servidor-de-teste", "conta": "conta-de-teste"})
    perfil_id, _ = criar_perfil_com_arquivos(app_client, {"Local State": b"{}"})

    resposta = app_client.post(f"/api/servidor/perfis/{perfil_id}/versoes")

    assert resposta.status_code == 409
    assert "senha do restic" in resposta.json()["detail"]
