from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import main, mover_pasta, pasta_de_dados
from backend.runtime import POINTER_FILE, RuntimeConfig, resolve_runtime, write_chosen_data_dir

SINCRONIZADO = {"com.apple.icloud.desktop"}


@pytest.fixture(autouse=True)
def _sem_mudanca_pendente(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(pasta_de_dados, "moved_to", None)


def _montagens():
    return [("/", "apfs"), ("/Volumes/Escritorio", "smbfs"), ("/Volumes/Disco", "apfs")]


def _sem_atributos(path: Path) -> set[str]:
    return set()


@pytest.fixture()
def casa(tmp_path: Path) -> Path:
    pasta = tmp_path / "casa"
    pasta.mkdir()
    return pasta


@pytest.mark.parametrize(
    ("relativo", "codigo"),
    [
        ("Library/Mobile Documents/com~apple~CloudDocs/CloakBrowser Manager", "icloud"),
        ("Library/Mobile Documents/com~apple~CloudDocs/Desktop/dados", "icloud"),
        ("Library/CloudStorage/OneDrive-Loja/dados", "nuvem"),
        ("Library/CloudStorage/GoogleDrive-loja/dados", "nuvem"),
        ("Library/CloudStorage/Dropbox/dados", "dropbox"),
        ("Dropbox/CloakBrowser Manager", "dropbox"),
        ("Dropbox (Pessoal)/dados", "dropbox"),
        ("Google Drive/dados", "nuvem"),
        ("OneDrive - Loja/dados", "nuvem"),
        ("Library/Application Support/CloakBrowser Manager", None),
        ("Documents/dados", None),
        ("Dropboxes/dados", None),
        ("Projetos/Dropbox-antigo-copia", None),
    ],
)
def test_lugar_proibido_pelo_caminho(casa: Path, relativo: str, codigo: str | None):
    achado = pasta_de_dados.classify(
        casa / relativo, "macos", casa, attributes=_sem_atributos, mounts=_montagens
    )

    assert (achado.code if achado else None) == codigo


def test_pasta_de_rede_pelo_caminho_unc():
    achado = pasta_de_dados.classify(Path("//servidor/compartilhada/dados"), "windows", None)

    assert achado is not None and achado.code == "rede"


def test_pasta_sincronizada_pelo_atributo_mesmo_sem_a_pasta_existir_ainda(casa: Path):
    (casa / "Documents").mkdir()

    def atributos(path: Path) -> set[str]:
        return SINCRONIZADO if path == casa / "Documents" else set()

    nova = casa / "Documents" / "CloakBrowser Manager"
    achado = pasta_de_dados.classify(nova, "macos", casa, attributes=atributos, mounts=_montagens)

    assert achado is not None and achado.code == "icloud"
    sem_sincronia = pasta_de_dados.classify(
        nova, "macos", casa, attributes=_sem_atributos, mounts=_montagens
    )
    assert sem_sincronia is None


def test_pasta_de_rede_pelo_ponto_de_montagem():
    achado = pasta_de_dados._by_mount(Path("/Volumes/Escritorio/dados"), _montagens)
    local = pasta_de_dados._by_mount(Path("/Volumes/Disco/dados"), _montagens)

    assert achado is not None and achado.code == "rede"
    assert local is None


def test_lista_de_montagens_do_mac_e_lida_do_comando_mount(monkeypatch: pytest.MonkeyPatch):
    saida = (
        "/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)\n"
        "//usuario@servidor/pasta on /Volumes/Escritorio (smbfs, nodev, nosuid, mounted by usuario)\n"
    )
    monkeypatch.setattr(
        pasta_de_dados.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=saida)
    )

    assert pasta_de_dados._mounts() == [("/", "apfs"), ("/Volumes/Escritorio", "smbfs")]


def test_comando_ausente_nao_derruba_a_conferencia(monkeypatch: pytest.MonkeyPatch, casa: Path):
    def falha(*args, **kwargs):
        raise subprocess.SubprocessError("sem comando")

    monkeypatch.setattr(pasta_de_dados.subprocess, "run", falha)

    assert pasta_de_dados._mounts() == []
    assert pasta_de_dados._synced_attributes(casa) == set()


def _mac(monkeypatch: pytest.MonkeyPatch, pasta: Path) -> None:
    monkeypatch.setattr(db, "DATA_DIR", pasta)
    monkeypatch.setattr(db, "DB_PATH", pasta / "profiles.db")
    monkeypatch.setattr(
        main.browser_mgr, "runtime", RuntimeConfig("macos", "native", "native-window", pasta)
    )
    monkeypatch.setattr(db, "RUNTIME", main.browser_mgr.runtime)
    db.init_db()


@pytest.fixture()
def navegador(monkeypatch: pytest.MonkeyPatch):
    from backend import browser_manager as module

    monkeypatch.setattr(main.browser_mgr, "launch", module.BrowserManager.launch.__get__(main.browser_mgr))
    contexto = MagicMock(pages=[])
    contexto.add_init_script = AsyncMock()
    abrir = AsyncMock(return_value=contexto)
    monkeypatch.setattr(module, "launch_persistent_context_async", abrir)
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    return abrir


@pytest.fixture()
def na_nuvem(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, app_client: TestClient) -> Path:
    pasta = tmp_path / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "CloakBrowser Manager"
    _mac(monkeypatch, pasta)
    return pasta


def _fotografia(raiz: Path) -> dict[str, str]:
    foto = {}
    for pasta, dirs, arquivos in os.walk(raiz):
        for nome in dirs:
            foto[(Path(pasta) / nome).relative_to(raiz).as_posix() + "/"] = "pasta"
        for nome in arquivos:
            caminho = Path(pasta) / nome
            foto[caminho.relative_to(raiz).as_posix()] = hashlib.sha256(caminho.read_bytes()).hexdigest()
    return foto


def _perfil_com_arquivos(client: TestClient, nome: str) -> dict:
    criado = client.post("/api/profiles", json={"name": nome, "tags": [{"tag": "loja"}]}).json()
    pasta = Path(db.get_profile(criado["id"])["user_data_dir"])
    (pasta / "Default").mkdir(parents=True)
    (pasta / "Default" / "Cookies").write_bytes(nome.encode() * 100)
    (pasta / "Vazia").mkdir()
    return criado


def test_pasta_de_nuvem_recusa_abrir_e_a_lista_continua(
    app_client: TestClient, na_nuvem: Path, navegador
):
    perfil = _perfil_com_arquivos(app_client, "Loja BR 07")
    antes = _fotografia(na_nuvem)

    resposta = app_client.post(f"/api/profiles/{perfil['id']}/launch")

    assert resposta.status_code == 400
    assert "iCloud Drive" in resposta.json()["detail"]
    assert "Mover a pasta de dados" in resposta.json()["detail"]
    navegador.assert_not_awaited()
    assert [p["name"] for p in app_client.get("/api/profiles").json()] == ["Loja BR 07"]
    assert _fotografia(na_nuvem) == antes
    situacao = app_client.get("/api/data-folder").json()
    assert situacao["blocked"] is True
    assert situacao["reason"] == "icloud"
    assert situacao["path"] == str(na_nuvem)


def test_pasta_comum_continua_abrindo_perfis(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, navegador
):
    _mac(monkeypatch, tmp_path / "Library" / "Application Support" / "CloakBrowser Manager")
    perfil = app_client.post("/api/profiles", json={"name": "Loja"}).json()

    resposta = app_client.post(f"/api/profiles/{perfil['id']}/launch")

    assert resposta.status_code == 200
    navegador.assert_awaited_once()
    assert app_client.get("/api/data-folder").json()["blocked"] is False
    app_client.post(f"/api/profiles/{perfil['id']}/stop")


def test_perfil_nao_abre_enquanto_a_pasta_esta_sendo_movida(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, navegador
):
    _mac(monkeypatch, tmp_path / "dados")
    perfil = app_client.post("/api/profiles", json={"name": "Loja"}).json()

    with pasta_de_dados.moving:
        resposta = app_client.post(f"/api/profiles/{perfil['id']}/launch")

    assert resposta.status_code == 400
    assert "sendo movida" in resposta.json()["detail"]
    navegador.assert_not_awaited()


def _padrao(casa_do_teste: Path) -> Path:
    return casa_do_teste / "Library" / "Application Support" / "CloakBrowser Manager"


@pytest.fixture()
def casa_do_teste() -> Path:
    return Path.home()


def test_mover_copia_tudo_confere_e_deixa_a_antiga_igual(
    app_client: TestClient, na_nuvem: Path, casa_do_teste: Path
):
    primeiro = _perfil_com_arquivos(app_client, "Loja BR 07")
    segundo = _perfil_com_arquivos(app_client, "Loja BR 08")
    (na_nuvem / "settings.json").write_text('{"mac_name": "Mac de casa"}', encoding="utf-8")
    antes = _fotografia(na_nuvem)

    resposta = app_client.post("/api/data-folder/move", json={})

    assert resposta.status_code == 200, resposta.text
    novo = _padrao(casa_do_teste)
    corpo = resposta.json()
    assert corpo["to_path"] == str(novo.resolve())
    assert corpo["needs_restart"] is True
    assert "continua intacta" in corpo["message"] and "à mão" in corpo["message"]
    assert _fotografia(na_nuvem) == antes
    copiados = {k: v for k, v in _fotografia(novo).items() if k != POINTER_FILE}
    assert copiados.keys() >= {k for k in antes if not k.startswith("profiles.db")}
    assert copiados["settings.json"] == antes["settings.json"]
    cookies = "profiles/" + primeiro["id"] + "/Default/Cookies"
    assert copiados[cookies] == antes[cookies]
    assert "profiles/" + segundo["id"] + "/Vazia/" in copiados
    with sqlite3.connect(novo / "profiles.db") as conn:
        linhas = conn.execute("SELECT id, name, user_data_dir FROM profiles ORDER BY name").fetchall()
        etiquetas = conn.execute("SELECT COUNT(*) FROM profile_tags").fetchone()[0]
    assert [linha[1] for linha in linhas] == ["Loja BR 07", "Loja BR 08"]
    assert etiquetas == 2
    for perfil_id, _, pasta in linhas:
        assert Path(pasta) == (novo / "profiles" / perfil_id).resolve()
        assert (Path(pasta) / "Default" / "Cookies").is_file()
    with sqlite3.connect(na_nuvem / "profiles.db") as conn:
        antigas = conn.execute("SELECT user_data_dir FROM profiles").fetchall()
    assert len(antigas) == 2 and all(str(na_nuvem) in linha[0] for linha in antigas)


def test_pasta_escolhida_sobrevive_a_reiniciar(
    app_client: TestClient, na_nuvem: Path, tmp_path: Path, casa_do_teste: Path
):
    _perfil_com_arquivos(app_client, "Loja BR 07")
    outra = tmp_path / "Meus dados" / "Manager"

    resposta = app_client.post("/api/data-folder/move", json={"destination": str(outra)})

    assert resposta.status_code == 200, resposta.text
    reiniciado = resolve_runtime("darwin", {}, casa_do_teste)
    assert reiniciado.data_dir == outra.resolve()
    situacao = app_client.get("/api/data-folder").json()
    assert situacao["path"] == str(na_nuvem)
    assert situacao["next_path"] == str(outra.resolve())
    assert (outra / "profiles.db").is_file()


def test_variavel_de_ambiente_vale_mais_que_a_pasta_escolhida(casa_do_teste: Path, tmp_path: Path):
    escolhida = tmp_path / "escolhida"
    write_chosen_data_dir("macos", escolhida, {}, casa_do_teste)

    assert resolve_runtime("darwin", {}, casa_do_teste).data_dir == escolhida
    fixa = {"CLOAKBROWSER_MANAGER_DATA_DIR": str(tmp_path / "fixa")}
    assert resolve_runtime("darwin", fixa, casa_do_teste).data_dir == tmp_path / "fixa"


def test_mover_recusa_com_variavel_de_ambiente(
    app_client: TestClient, na_nuvem: Path, monkeypatch: pytest.MonkeyPatch, casa_do_teste: Path
):
    monkeypatch.setenv("CLOAKBROWSER_MANAGER_DATA_DIR", str(na_nuvem))

    resposta = app_client.post("/api/data-folder/move", json={})

    assert resposta.status_code == 409
    assert "variável de ambiente" in resposta.json()["detail"]
    assert not _padrao(casa_do_teste).exists()


def test_mover_recusa_com_perfil_aberto(app_client: TestClient, na_nuvem: Path, casa_do_teste: Path):
    perfil = _perfil_com_arquivos(app_client, "Loja")
    main.browser_mgr.running[perfil["id"]] = MagicMock()
    try:
        resposta = app_client.post("/api/data-folder/move", json={})
    finally:
        main.browser_mgr.running.pop(perfil["id"], None)

    assert resposta.status_code == 409
    assert "Feche todos os perfis" in resposta.json()["detail"]
    assert not _padrao(casa_do_teste).exists()


@pytest.mark.parametrize("trabalho", ["subida", "pendentes"])
def test_mover_recusa_com_envio_ao_servidor_em_curso(
    app_client: TestClient, na_nuvem: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, trabalho: str
):
    _perfil_com_arquivos(app_client, "Loja")
    emprestimo = main.browser_mgr.emprestimo
    if trabalho == "subida":
        monkeypatch.setattr(emprestimo.subida, "ativa", lambda: True)
    else:
        monkeypatch.setattr(emprestimo, "pendentes", lambda: ["abc"])

    resposta = app_client.post("/api/data-folder/move", json={"destination": str(tmp_path / "nova")})

    assert resposta.status_code == 409
    assert "enviado ao servidor" in resposta.json()["detail"]
    assert not (tmp_path / "nova").exists()


def test_depois_de_mover_perfil_so_abre_com_o_manager_reiniciado(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, navegador
):
    _mac(monkeypatch, tmp_path / "dados")
    perfil = app_client.post("/api/profiles", json={"name": "Loja"}).json()

    movida = app_client.post("/api/data-folder/move", json={"destination": str(tmp_path / "nova")})
    resposta = app_client.post(f"/api/profiles/{perfil['id']}/launch")

    assert movida.status_code == 200, movida.text
    assert resposta.status_code == 400
    assert resposta.json()["detail"] == (
        "A pasta de dados foi movida. Feche e abra o Manager de novo antes de abrir perfis."
    )
    navegador.assert_not_awaited()


@pytest.mark.parametrize("quando", ["sem mover", "movendo", "depois de mover"])
async def test_envio_ao_servidor_nao_comeca_sozinho_durante_nem_depois_de_mover(
    tmp_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, quando: str
):
    from backend import catalogo

    _mac(monkeypatch, tmp_path / "dados")
    emprestimo = main.browser_mgr.emprestimo
    reenviar, rodar = AsyncMock(return_value=True), AsyncMock()
    monkeypatch.setattr(emprestimo, "pendentes", lambda: ["abc"])
    monkeypatch.setattr(emprestimo, "reenviar", reenviar)
    monkeypatch.setattr(emprestimo.subida, "_rodar", rodar)
    monkeypatch.setattr(emprestimo.subida, "_tarefa", None)
    monkeypatch.setattr(catalogo, "subida_ativa", lambda: True)
    monkeypatch.setattr(catalogo, "sem_envio", lambda: [{"id": "abc"}])
    if quando == "depois de mover":
        mover_pasta.move(Path(db.DATA_DIR), tmp_path / "nova", "macos")

    async def tentar_enviar() -> bool:
        comecou = emprestimo.subida.iniciar()
        await emprestimo.varrer()
        return comecou

    if quando == "movendo":
        with pasta_de_dados.moving:
            comecou = await tentar_enviar()
    else:
        comecou = await tentar_enviar()
    if emprestimo.subida._tarefa is not None:
        await emprestimo.subida._tarefa

    enviou = quando == "sem mover"
    assert comecou is enviou
    assert reenviar.await_count == (1 if enviou else 0)
    assert rodar.await_count == (1 if enviou else 0)


def test_mover_recusa_destino_com_arquivos_e_nao_mexe_neles(
    app_client: TestClient, na_nuvem: Path, tmp_path: Path
):
    _perfil_com_arquivos(app_client, "Loja")
    ocupada = tmp_path / "ocupada"
    ocupada.mkdir()
    (ocupada / "meu.txt").write_text("meu", encoding="utf-8")
    antes = _fotografia(ocupada)

    resposta = app_client.post("/api/data-folder/move", json={"destination": str(ocupada)})

    assert resposta.status_code == 409
    assert "já tem arquivos" in resposta.json()["detail"]
    assert _fotografia(ocupada) == antes


@pytest.mark.parametrize(
    "destino",
    ["Library/Mobile Documents/com~apple~CloudDocs/Novo", "Dropbox/Novo"],
)
def test_mover_recusa_destino_em_lugar_proibido(
    app_client: TestClient, na_nuvem: Path, casa_do_teste: Path, destino: str
):
    resposta = app_client.post(
        "/api/data-folder/move", json={"destination": str(casa_do_teste / destino)}
    )

    assert resposta.status_code == 409
    assert "Escolha uma pasta que não seja de nuvem nem de rede" in resposta.json()["detail"]
    assert not (casa_do_teste / destino).exists()


@pytest.mark.parametrize("destino", ["relativa/pasta", "dentro"])
def test_mover_recusa_caminho_relativo_e_pasta_dentro_da_atual(
    app_client: TestClient, na_nuvem: Path, destino: str
):
    alvo = str(na_nuvem / "dentro") if destino == "dentro" else destino

    resposta = app_client.post("/api/data-folder/move", json={"destination": alvo})

    assert resposta.status_code == 409


def test_conferencia_que_acha_falta_nao_troca_de_pasta(
    app_client: TestClient, na_nuvem: Path, monkeypatch: pytest.MonkeyPatch, casa_do_teste: Path
):
    perfil = _perfil_com_arquivos(app_client, "Loja")
    antes = _fotografia(na_nuvem)
    copiar = mover_pasta._copy_all

    def copia_incompleta(origem: Path, destino: Path) -> int:
        total = copiar(origem, destino)
        (destino / "profiles" / perfil["id"] / "Default" / "Cookies").unlink()
        return total

    monkeypatch.setattr(mover_pasta, "_copy_all", copia_incompleta)

    resposta = app_client.post("/api/data-folder/move", json={})

    assert resposta.status_code == 409
    assert "faltando" in resposta.json()["detail"]
    assert "Cookies" in resposta.json()["detail"]
    assert _fotografia(na_nuvem) == antes
    assert not (_padrao(casa_do_teste) / POINTER_FILE).exists()
    assert resolve_runtime("darwin", {}, casa_do_teste).data_dir == _padrao(casa_do_teste)


def test_mover_com_pasta_de_dados_ainda_sem_banco(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, casa_do_teste: Path
):
    pasta = tmp_path / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "Novo"
    pasta.mkdir(parents=True)
    monkeypatch.setattr(db, "DATA_DIR", pasta)
    monkeypatch.setattr(
        main.browser_mgr, "runtime", RuntimeConfig("macos", "native", "native-window", pasta)
    )
    (pasta / "settings.json").write_text("{}", encoding="utf-8")

    resposta = app_client.post("/api/data-folder/move", json={})

    assert resposta.status_code == 200, resposta.text
    assert (_padrao(casa_do_teste) / "settings.json").read_text(encoding="utf-8") == "{}"
    assert (pasta / "settings.json").is_file()


def test_ligacao_quebrada_do_chromium_vai_junto_como_ligacao(
    app_client: TestClient, na_nuvem: Path, casa_do_teste: Path
):
    perfil = _perfil_com_arquivos(app_client, "Loja")
    trava = Path(db.get_profile(perfil["id"])["user_data_dir"]) / "SingletonLock"
    try:
        os.symlink("host-123", trava)
    except (OSError, NotImplementedError):
        pytest.skip("este computador não cria ligações simbólicas")

    resposta = app_client.post("/api/data-folder/move", json={})

    assert resposta.status_code == 200, resposta.text
    copiada = _padrao(casa_do_teste) / "profiles" / perfil["id"] / "SingletonLock"
    assert copiada.is_symlink() and os.readlink(copiada) == "host-123"
    assert trava.is_symlink()


def test_linha_de_inicio_do_log_diz_que_a_pasta_esta_bloqueada(
    app_client: TestClient, na_nuvem: Path
):
    from backend import diagnostics

    linha = diagnostics.startup_line(main.browser_mgr)

    assert f"data_dir={na_nuvem} blocked=icloud" in linha
    assert pasta_de_dados.current_restriction("macos") is not None


def test_pasta_padrao_do_mac_nao_consulta_atributos_nem_incomoda(casa: Path):
    padrao = casa / "Library" / "Application Support" / "CloakBrowser Manager"
    padrao.mkdir(parents=True)

    def nao_deveria_ser_chamado(path: Path) -> set[str]:
        raise AssertionError("a pasta padrão não precisa de atributos")

    achado = pasta_de_dados.classify(
        padrao, "macos", casa, attributes=nao_deveria_ser_chamado, mounts=_montagens
    )

    assert achado is None
