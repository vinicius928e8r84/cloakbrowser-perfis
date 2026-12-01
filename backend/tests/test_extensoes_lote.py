from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import emprestimo, extensions
from backend.tests.apoio_servidor import DoisMacs
from backend.tests.test_catalogo import conferir, criar, entrar, entrar_no_b, ir_para
from backend.tests.test_extensions import FIXED_ID, FIXED_KEY, make_extension

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)

ENTRADA = f"extensions/{FIXED_ID}"


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return DoisMacs(tmp_path, monkeypatch)


@pytest.fixture()
def dois(app_client: TestClient, macs: DoisMacs):
    entrar(app_client, macs, "Mac A", "primeiro")
    return app_client, macs


def versoes(macs: DoisMacs, perfil_id: str) -> int:
    return len(list((macs.servidor / "perfis" / perfil_id / "restic" / "snapshots").iterdir()))


def trava_de(macs: DoisMacs, perfil_id: str) -> bool:
    return (macs.servidor / "perfis" / perfil_id / "trava").exists()


def aplicar(client: TestClient, caminho: str, corpo: dict) -> list[dict]:
    resposta = client.post(caminho, json=corpo)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def extensoes_de(perfil_id: str) -> list[str]:
    return db.get_profile(perfil_id)["extension_paths"]


def pasta_da_extensao(perfil_id: str) -> Path:
    return extensions.profile_home(perfil_id) / ENTRADA


def travar_em_b(client: TestClient, macs: DoisMacs, perfil_id: str) -> None:
    entrar_no_b(client, macs)
    conferir(client)
    assert client.post(f"/api/servidor/perfis/{perfil_id}/trava").status_code == 200
    ir_para(client, macs, "Mac A")


def test_aplicar_em_tres_perfis_com_um_travado_por_b_muda_dois_e_pula_um_e_tentar_de_novo_muda_o_terceiro(
    dois, tmp_path: Path
):
    client, macs = dois
    p1, p2, p3 = (criar(client, f"Loja {n}")["id"] for n in (1, 2, 3))
    travar_em_b(client, macs, p2)
    antes = {p: versoes(macs, p) for p in (p1, p2, p3)}
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)

    resultados = aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2, p3]})

    assert [r["result"] for r in resultados] == ["adicionada", "pulado", "adicionada"]
    assert resultados[0]["mensagem"] == "Pegou a trava, gravou, enviou e soltou."
    assert resultados[1]["mac"] == "Mac B"
    assert resultados[1]["mensagem"].startswith("Com Mac B desde ")
    assert resultados[1]["mensagem"].endswith("Não mudou.")
    assert [extensoes_de(p) for p in (p1, p2, p3)] == [[ENTRADA], [], [ENTRADA]]
    assert not pasta_da_extensao(p2).exists()
    assert [versoes(macs, p) - antes[p] for p in (p1, p2, p3)] == [1, 0, 1]
    assert [trava_de(macs, p) for p in (p1, p2, p3)] == [False, True, False]

    ir_para(client, macs, "Mac B")
    assert client.delete(f"/api/servidor/perfis/{p2}/trava").status_code == 200
    ir_para(client, macs, "Mac A")
    de_novo = aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p2]})

    assert [r["result"] for r in de_novo] == ["adicionada"]
    assert extensoes_de(p2) == [ENTRADA]
    assert versoes(macs, p2) - antes[p2] == 1
    assert not trava_de(macs, p2)


def test_a_pasta_da_extensao_chega_ao_b_e_tirar_em_b_tira_em_a(dois, tmp_path: Path):
    client, macs = dois
    perfil = criar(client, "Loja")["id"]
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)
    aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [perfil]})

    entrar_no_b(client, macs)
    conferir(client)
    assert not pasta_da_extensao(perfil).exists()
    assert client.put(f"/api/profiles/{perfil}", json={"notes": "b"}).status_code == 200
    assert (pasta_da_extensao(perfil) / "manifest.json").is_file()
    assert (pasta_da_extensao(perfil) / "background.js").read_text(encoding="utf-8") == "console.log('x')"
    assert extensoes_de(perfil) == [ENTRADA]
    removida = client.post(f"/api/profiles/{perfil}/extensions/remove", json={"entry": ENTRADA})
    assert removida.status_code == 200

    ir_para(client, macs, "Mac A")
    assert client.put(f"/api/profiles/{perfil}", json={"notes": "a"}).status_code == 200
    assert not pasta_da_extensao(perfil).exists()
    assert extensoes_de(perfil) == []


def test_baixar_uma_versao_sem_a_parte_das_extensoes_nao_apaga_a_pasta_local(dois, monkeypatch):
    client, macs = dois
    perfil = criar(client, "Loja")["id"]
    entrar_no_b(client, macs)
    conferir(client)
    local = pasta_da_extensao(perfil)
    local.mkdir(parents=True)
    (local / "manifest.json").write_text("{}", encoding="utf-8")

    ir_para(client, macs, "Mac A")
    nova = emprestimo.Emprestimo._enviar
    resumo = emprestimo._resumo

    def enviar_como_antes(pasta, perfil_id, mac, tags):
        with monkeypatch.context() as antigo:
            antigo.setattr(emprestimo, "_resumo", lambda i: {**resumo(i), "extensoes": False})
            antigo.setattr(emprestimo, "_caminho_das_extensoes", lambda i: "profiles/" + i)
            return nova(pasta, perfil_id, mac, tags)

    with monkeypatch.context() as antes:
        antes.setattr(emprestimo.Emprestimo, "_enviar", staticmethod(enviar_como_antes))
        assert client.put(f"/api/profiles/{perfil}", json={"notes": "versão antiga"}).status_code == 200
    ir_para(client, macs, "Mac B")

    assert client.put(f"/api/profiles/{perfil}", json={"notes": "b"}).status_code == 200
    assert (local / "manifest.json").read_text(encoding="utf-8") == "{}"


def test_usar_tambem_em_pula_o_travado_e_atualizar_so_muda_quem_esta_livre(dois, tmp_path: Path):
    client, macs = dois
    p1, p2, p3 = (criar(client, f"Loja {n}")["id"] for n in (1, 2, 3))
    velha = make_extension(tmp_path / "v1", "Bloqueador", version="1.4.0", key=FIXED_KEY)
    aplicar(client, "/api/extensions/add", {"folder": str(velha), "profile_ids": [p1]})
    travar_em_b(client, macs, p2)

    copiadas = aplicar(client, f"/api/profiles/{p1}/extensions/copy", {"entry": ENTRADA, "profile_ids": [p2, p3]})
    assert [r["result"] for r in copiadas] == ["pulado", "copiada"]
    assert [extensoes_de(p) for p in (p2, p3)] == [[], [ENTRADA]]

    ir_para(client, macs, "Mac B")
    assert client.delete(f"/api/servidor/perfis/{p2}/trava").status_code == 200
    ir_para(client, macs, "Mac A")
    aplicar(client, f"/api/profiles/{p1}/extensions/copy", {"entry": ENTRADA, "profile_ids": [p2]})
    travar_em_b(client, macs, p3)
    nova = make_extension(tmp_path / "v2", "Bloqueador", version="1.5.0", key=FIXED_KEY)
    corpo = {"folder": str(nova), "entry": ENTRADA, "profile_ids": [p1, p2, p3]}

    resultados = aplicar(client, "/api/extensions/update", corpo)

    assert [r["result"] for r in resultados] == ["atualizada", "atualizada", "pulado"]
    versao = lambda p: extensions.describe_entry(p, ENTRADA).version  # noqa: E731
    assert [versao(p) for p in (p1, p2, p3)] == ["1.5.0", "1.5.0", "1.4.0"]


def test_uma_so_extensao_em_perfil_travado_por_b_e_recusada_com_o_nome_do_mac(dois, tmp_path: Path):
    client, macs = dois
    perfil = criar(client, "Loja")["id"]
    travar_em_b(client, macs, perfil)
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)

    resposta = client.post(f"/api/profiles/{perfil}/extensions", json={"folder": str(pasta)})

    assert resposta.status_code == 409
    assert "Mac B" in resposta.json()["detail"]
    assert extensoes_de(perfil) == []


def test_pasta_ruim_nao_pega_trava_de_ninguem(dois, tmp_path: Path):
    client, macs = dois
    perfil = criar(client, "Loja")["id"]
    antes = versoes(macs, perfil)

    resposta = client.post("/api/extensions/add", json={"folder": str(tmp_path / "nao-existe"), "profile_ids": [perfil]})

    assert resposta.status_code == 400
    assert versoes(macs, perfil) == antes
    assert not trava_de(macs, perfil)


def test_desligado_aplica_sem_trava_e_sem_servidor(app_client: TestClient, macs: DoisMacs, tmp_path: Path, monkeypatch):
    from backend import servidor_routes

    macs.entrar("Mac A", app_client)
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: pytest.fail("falou com o servidor"))
    perfil = criar(app_client, "Loja")["id"]
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)

    resultados = aplicar(app_client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [perfil]})

    assert [(r["result"], r["mensagem"]) for r in resultados] == [("adicionada", "Gravou.")]
    assert extensoes_de(perfil) == [ENTRADA]


def test_perfil_arquivado_no_lote_sai_no_resultado_e_nao_barra_os_outros(dois, tmp_path: Path):
    client, macs = dois
    p1, p2 = (criar(client, f"Loja {n}")["id"] for n in (1, 2))
    db.archive_profile(p2)
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)

    resultados = aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2]})

    assert [r["result"] for r in resultados] == ["adicionada", "falhou"]
    assert "arquivado" in resultados[1]["mensagem"]
    assert [extensoes_de(p) for p in (p1, p2)] == [[ENTRADA], []]
    assert not trava_de(macs, p2)


def test_copiar_para_quem_ja_tinha_nao_gera_versao_nova(dois, tmp_path: Path):
    client, macs = dois
    p1, p2 = (criar(client, f"Loja {n}")["id"] for n in (1, 2))
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)
    aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2]})
    antes = versoes(macs, p2)

    resultados = aplicar(client, f"/api/profiles/{p1}/extensions/copy", {"entry": ENTRADA, "profile_ids": [p2]})

    assert [(r["result"], r["mensagem"]) for r in resultados] == [("ja_tinha", "Já tinha. Não mudou.")]
    assert versoes(macs, p2) == antes
    assert not trava_de(macs, p2)


def test_erro_inesperado_no_meio_do_lote_mostra_o_resultado_de_cada_perfil(dois, tmp_path: Path, monkeypatch):
    client, macs = dois
    p1, p2, p3 = (criar(client, f"Loja {n}")["id"] for n in (1, 2, 3))
    pasta = make_extension(tmp_path / "origem", "Bloqueador", key=FIXED_KEY)
    original = extensions.add

    def quebra_no_segundo(perfil, folder):
        if perfil["id"] == p2:
            raise RuntimeError("disco sumiu")
        return original(perfil, folder)

    monkeypatch.setattr(extensions, "add", quebra_no_segundo)

    resultados = aplicar(client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2, p3]})

    assert [r["result"] for r in resultados] == ["adicionada", "falhou", "adicionada"]
    assert resultados[1]["mensagem"] == "Algo deu errado neste perfil e ele ficou sem a mudança. Tente de novo."
    assert [extensoes_de(p) for p in (p1, p2, p3)] == [[ENTRADA], [], [ENTRADA]]
    assert not trava_de(macs, p2)


def _desligado(app_client: TestClient, macs: DoisMacs, nomes: tuple[str, ...]) -> list[str]:
    macs.entrar("Mac A", app_client)
    return [criar(app_client, nome)["id"] for nome in nomes]


def test_pasta_sem_key_ganha_o_mesmo_id_em_todos_os_perfis_do_lote_e_nas_adicoes_seguintes(
    app_client: TestClient, macs: DoisMacs, tmp_path: Path
):
    p1, p2, p3 = _desligado(app_client, macs, ("Loja 1", "Loja 2", "Loja 3"))
    pasta = make_extension(tmp_path / "origem", "Sem Key")
    original = (pasta / "manifest.json").read_text(encoding="utf-8")

    resultados = aplicar(app_client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2]})
    depois = aplicar(app_client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p3]})

    ids = {r["extensao"]["ext_id"] for r in resultados + depois}
    assert len(ids) == 1
    assert all(r["extensao"]["key_created"] for r in resultados)
    entrada = f"extensions/{ids.pop()}"
    assert [extensoes_de(p) for p in (p1, p2, p3)] == [[entrada]] * 3
    assert (pasta / "manifest.json").read_text(encoding="utf-8") == original
    copiada = aplicar(app_client, f"/api/profiles/{p1}/extensions/copy", {"entry": entrada, "profile_ids": [p2]})
    assert [r["result"] for r in copiada] == ["ja_tinha"]
    nova = make_extension(tmp_path / "v2", "Sem Key", version="2.0.0")
    corpo = {"folder": str(nova), "entry": entrada, "profile_ids": [p1, p2, p3]}
    assert [r["result"] for r in aplicar(app_client, "/api/extensions/update", corpo)] == ["atualizada"] * 3


def test_pasta_com_key_mantem_a_key_dela_em_todos_os_perfis(app_client: TestClient, macs: DoisMacs, tmp_path: Path):
    p1, p2 = _desligado(app_client, macs, ("Loja 1", "Loja 2"))
    pasta = make_extension(tmp_path / "origem", "Com Key", key=FIXED_KEY)
    original = (pasta / "manifest.json").read_text(encoding="utf-8")

    resultados = aplicar(app_client, "/api/extensions/add", {"folder": str(pasta), "profile_ids": [p1, p2]})

    assert [(r["extensao"]["ext_id"], r["extensao"]["key_created"]) for r in resultados] == [(FIXED_ID, False)] * 2
    for perfil in (p1, p2):
        assert extensions.read_manifest(pasta_da_extensao(perfil))["key"] == FIXED_KEY
    assert (pasta / "manifest.json").read_text(encoding="utf-8") == original
