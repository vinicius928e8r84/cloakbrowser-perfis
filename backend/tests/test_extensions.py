from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import database as db
from backend import extension_routes, extensions, subida_extensoes
from backend.browser_manager import BrowserManager
from backend.tests.test_browser_manager import NATIVE_RUNTIME, _launch_profile

FIXED_KEY = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAu7UpkAEEJ8QUwW8ByI9/kMw7XZWGudHoQAdUJlXelrPLdsJlRcIt9OW9jKyL+rNnQRAbtQmtkct59TEpCxry9jLvoxOJTRhG/YYBO7DBh2h4JhS/ArzAhQZbvcBKHRghW9mjzKHTf54KaRRVAU4u9LOodb7KRob9qYTbiAbGGo9kxxFmK7uuUywte8fm6lfP7jwFqP/gmjOWxDGQsAbj+WGCLQYU7eeYQf91v4UN3nSqXJwLCfR3wss9TAeco3OSbl48LJwMAEQsPFjza99PNKyKLBS52s49JXWED3fahZTIlrfAR0cnhiFhndezAY+OV1zrierIfgMjuSAJwdcC/wIDAQAB"
)
FIXED_ID = "ffoplfnobmjkffkdbgnhbgfhpcpjbjja"


def make_extension(root: Path, name: str, *, version: str = "1.0.0", key: str | None = None) -> Path:
    folder = root / name.replace(" ", "-").lower()
    folder.mkdir(parents=True)
    manifest = {"manifest_version": 3, "name": name, "version": version}
    if key:
        manifest["key"] = key
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "background.js").write_text("console.log('x')", encoding="utf-8")
    return folder


def new_profile(client, name: str = "Loja 01", **extra) -> dict:
    resp = client.post("/api/profiles", json={"name": name, **extra})
    assert resp.status_code == 201, resp.text
    return resp.json()


def add(client, profile_id: str, folder: Path):
    return client.post(f"/api/profiles/{profile_id}/extensions", json={"folder": str(folder)})


def test_known_key_gives_the_chrome_extension_id():
    assert extensions.extension_id(FIXED_KEY) == FIXED_ID


def test_generated_key_is_a_valid_public_key_and_unique():
    first, second = extensions.new_key(), extensions.new_key()
    assert first != second
    assert len(extensions.extension_id(first)) == 32


def test_add_without_key_creates_key_in_copy_and_id_survives_moving_the_profile_folder(
    app_client, tmp_path, monkeypatch
):
    original = make_extension(tmp_path / "origem", "Bloqueador de anúncios")
    original_manifest = (original / "manifest.json").read_text(encoding="utf-8")
    profile = new_profile(app_client)

    resp = add(app_client, profile["id"], original)

    assert resp.status_code == 201
    added = resp.json()
    assert added["key_created"] is True
    assert added["name"] == "Bloqueador de anúncios"
    assert added["version"] == "1.0.0"
    assert len(added["ext_id"]) == 32
    assert (original / "manifest.json").read_text(encoding="utf-8") == original_manifest

    stored = app_client.get(f"/api/profiles/{profile['id']}").json()["extension_paths"]
    assert stored == [f"extensions/{added['ext_id']}"]
    copy_manifest = json.loads(
        (extensions.profile_home(profile["id"]) / stored[0] / "manifest.json").read_text(encoding="utf-8")
    )
    assert extensions.extension_id(copy_manifest["key"]) == added["ext_id"]

    old_data_dir = Path(db.DATA_DIR)
    new_data_dir = tmp_path / "outro-lugar"
    shutil.move(str(old_data_dir / "profile-home"), str(tmp_path / "profile-home-movido"))
    (new_data_dir).mkdir()
    shutil.move(str(tmp_path / "profile-home-movido"), str(new_data_dir / "profile-home"))
    monkeypatch.setattr(db, "DATA_DIR", new_data_dir)

    listed = app_client.get(f"/api/profiles/{profile['id']}/extensions").json()
    assert [item["ext_id"] for item in listed] == [added["ext_id"]]
    assert extensions.launch_paths({"id": profile["id"], "extension_paths": stored}) == [
        str(new_data_dir / "profile-home" / profile["id"] / stored[0])
    ]


def test_add_with_existing_key_keeps_it_and_says_it_already_existed(app_client, tmp_path):
    original = make_extension(tmp_path, "Tradutor", key=FIXED_KEY)
    profile = new_profile(app_client)

    added = add(app_client, profile["id"], original).json()

    assert added["key_created"] is False
    assert added["ext_id"] == FIXED_ID
    copied = extensions.profile_home(profile["id"]) / added["entry"] / "manifest.json"
    assert json.loads(copied.read_text(encoding="utf-8"))["key"] == FIXED_KEY


def test_add_rejects_folder_without_manifest_and_repeated_extension(app_client, tmp_path):
    profile = new_profile(app_client)
    empty = tmp_path / "vazia"
    empty.mkdir()
    resp = add(app_client, profile["id"], empty)
    assert resp.status_code == 400
    assert "manifest.json" in resp.json()["detail"]

    folder = make_extension(tmp_path, "Tradutor", key=FIXED_KEY)
    assert add(app_client, profile["id"], folder).status_code == 201
    again = add(app_client, profile["id"], folder)
    assert again.status_code == 400
    assert "já está neste perfil" in again.json()["detail"]


def update(client, profile_id: str, entry: str, folder: Path):
    return client.post(
        f"/api/profiles/{profile_id}/extensions/update", json={"entry": entry, "folder": str(folder)}
    )


def test_update_with_another_extension_is_refused_and_keeps_the_copy(app_client, tmp_path):
    blocker = make_extension(tmp_path / "a", "Bloqueador de anúncios")
    translator = make_extension(tmp_path / "b", "Tradutor")
    profile = new_profile(app_client)
    added = add(app_client, profile["id"], blocker).json()

    resp = update(app_client, profile["id"], added["entry"], translator)

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Esta pasta é do Tradutor, não do Bloqueador de anúncios."
    listed = app_client.get(f"/api/profiles/{profile['id']}/extensions").json()
    assert [(i["name"], i["version"]) for i in listed] == [("Bloqueador de anúncios", "1.0.0")]


def test_update_with_a_newer_folder_keeps_the_same_id_and_replaces_the_copy(app_client, tmp_path):
    older = make_extension(tmp_path / "a", "Bloqueador de anúncios", version="1.4.0")
    newer = make_extension(tmp_path / "b", "Bloqueador de anúncios", version="1.5.0")
    (newer / "novo.js").write_text("novo", encoding="utf-8")
    profile = new_profile(app_client)
    added = add(app_client, profile["id"], older).json()

    resp = update(app_client, profile["id"], added["entry"], newer)

    assert resp.status_code == 200
    assert resp.json()["ext_id"] == added["ext_id"]
    assert resp.json()["version"] == "1.5.0"
    copy = extensions.profile_home(profile["id"]) / added["entry"]
    assert (copy / "novo.js").exists()
    assert not list(copy.parent.glob(".*"))
    assert (older / "manifest.json").exists() and (newer / "novo.js").exists()


def test_update_refuses_a_folder_with_a_different_key(app_client, tmp_path):
    keyed = make_extension(tmp_path / "a", "Tradutor", key=FIXED_KEY)
    other = make_extension(tmp_path / "b", "Tradutor", key=extensions.new_key())
    profile = new_profile(app_client)
    added = add(app_client, profile["id"], keyed).json()

    resp = update(app_client, profile["id"], added["entry"], other)

    assert resp.status_code == 400


def test_remove_deletes_only_the_copy_and_keeps_original_and_browser_data(app_client, tmp_path):
    original = make_extension(tmp_path, "Tradutor")
    profile = new_profile(app_client)
    browser_file = Path(profile["user_data_dir"]) / "Default" / "Local Extension Settings" / "dados.ldb"
    browser_file.parent.mkdir(parents=True)
    browser_file.write_text("o que a extensão guardou", encoding="utf-8")
    added = add(app_client, profile["id"], original).json()

    resp = app_client.post(f"/api/profiles/{profile['id']}/extensions/remove", json={"entry": added["entry"]})

    assert resp.status_code == 200
    assert not (extensions.profile_home(profile["id"]) / added["entry"]).exists()
    assert (original / "manifest.json").exists() and (original / "background.js").exists()
    assert browser_file.read_text(encoding="utf-8") == "o que a extensão guardou"
    assert app_client.get(f"/api/profiles/{profile['id']}").json()["extension_paths"] == []


def test_copy_to_other_profile_shows_also_in_and_newer_version_badge(app_client, tmp_path):
    older = make_extension(tmp_path / "a", "Tradutor", version="1.4.0", key=FIXED_KEY)
    newer = make_extension(tmp_path / "b", "Tradutor", version="1.5.0", key=FIXED_KEY)
    first, second, third = (new_profile(app_client, name) for name in ("Loja 01", "Loja 02", "Loja 03"))
    add(app_client, first["id"], older)
    add(app_client, second["id"], newer)

    copied = app_client.post(
        f"/api/profiles/{first['id']}/extensions/copy",
        json={"entry": f"extensions/{FIXED_ID}", "profile_ids": [second["id"], third["id"]]},
    )
    assert [r["result"] for r in copied.json()] == ["ja_tinha", "copiada"]

    one = app_client.get(f"/api/profiles/{first['id']}/extensions").json()[0]
    assert one["also_in"] == ["Loja 02", "Loja 03"]
    assert one["newer_elsewhere"] == "1.5.0"
    alone = new_profile(app_client, "Sozinho")
    add(app_client, alone["id"], make_extension(tmp_path / "c", "Outra"))
    assert app_client.get(f"/api/profiles/{alone['id']}/extensions").json()[0]["also_in"] == []


def test_create_profile_copying_extensions_from_another_and_adding_a_folder(app_client, tmp_path):
    source = new_profile(app_client, "Origem")
    add(app_client, source["id"], make_extension(tmp_path / "a", "Tradutor", key=FIXED_KEY))
    extra = make_extension(tmp_path / "b", "Bloqueador de anúncios")

    resp = app_client.post(
        "/api/profiles",
        json={"name": "Nova", "extension_copy_from": source["id"], "extension_folders": [str(extra)]},
    )

    assert resp.status_code == 201
    names = [i["name"] for i in app_client.get(f"/api/profiles/{resp.json()['id']}/extensions").json()]
    assert names == ["Tradutor", "Bloqueador de anúncios"]
    assert len(app_client.get("/api/profiles").json()) == 2


def test_create_profile_with_a_bad_folder_creates_nothing(app_client, tmp_path):
    resp = app_client.post("/api/profiles", json={"name": "Nova", "extension_folders": [str(tmp_path)]})

    assert resp.status_code == 400
    assert app_client.get("/api/profiles").json() == []


def test_duplicate_copies_the_extensions_into_the_clone(app_client, tmp_path):
    source = new_profile(app_client)
    added = add(app_client, source["id"], make_extension(tmp_path, "Tradutor")).json()

    clone = app_client.post(f"/api/profiles/{source['id']}/duplicate").json()

    assert (extensions.profile_home(clone["id"]) / added["entry"] / "manifest.json").exists()
    assert (extensions.profile_home(source["id"]) / added["entry"] / "manifest.json").exists()


def test_old_absolute_path_still_listed_and_launched(app_client, tmp_path):
    legacy = make_extension(tmp_path, "Antiga")
    profile = new_profile(app_client, extension_paths=[str(legacy)])

    listed = app_client.get(f"/api/profiles/{profile['id']}/extensions").json()

    assert [(i["name"], i["managed"]) for i in listed] == [("Antiga", False)]
    assert extensions.launch_paths({"id": profile["id"], "extension_paths": [str(legacy)]}) == [str(legacy)]
    app_client.post(f"/api/profiles/{profile['id']}/extensions/remove", json={"entry": str(legacy)})
    assert legacy.exists()


def test_pick_folder_returns_what_the_mac_window_chose(app_client, monkeypatch):
    monkeypatch.setattr(extension_routes, "choose_folder", AsyncMock(return_value="/pasta/ext"))

    assert app_client.post("/api/extensions/pick-folder").json() == {"path": "/pasta/ext"}


def test_pick_folder_outside_the_mac_says_so_in_portuguese(app_client, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")

    resp = app_client.post("/api/extensions/pick-folder")

    assert resp.status_code == 501
    assert "só existe no Mac" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_launcher_gets_the_place_inside_the_profile_as_a_real_path(monkeypatch, tmp_path):
    from backend import browser_manager as module

    context = MagicMock(pages=[])
    context.add_init_script = AsyncMock()
    manager = BrowserManager(NATIVE_RUNTIME)
    manager._wait_for_cdp = AsyncMock()
    launch = AsyncMock(return_value=context)
    monkeypatch.setattr(module, "launch_persistent_context_async", launch)
    monkeypatch.setattr(db, "DATA_DIR", tmp_path / "dados")
    profile = _launch_profile(tmp_path)
    profile["extension_paths"] = [f"extensions/{FIXED_ID}", "/tmp/antiga"]

    await manager.launch(profile)

    expected = tmp_path / "dados" / "profile-home" / "profile-1" / "extensions" / FIXED_ID
    assert launch.await_args.kwargs["extension_paths"] == [str(expected.resolve()), "/tmp/antiga"]


def test_pasta_sem_key_trazida_para_dentro_usa_a_mesma_key_da_pasta_em_todo_perfil(tmp_db: Path, tmp_path: Path):
    pasta = make_extension(tmp_path / "origem", "Sem Key")
    um, dois, tres = (db.create_profile(name=nome) for nome in ("Loja 1", "Loja 2", "Loja 3"))
    for perfil in (um, dois):
        db.update_profile(perfil["id"], extension_paths=[str(pasta)])
        perfil["extension_paths"] = [str(pasta)]

    trazidas = [extensions.bring_inside(perfil, str(pasta)) for perfil in (um, dois)]
    somada = extensions.add(tres, str(pasta))

    assert {info.ext_id for info in trazidas} == {somada.ext_id}
    assert all(info.key_created for info in trazidas)
    assert "key" not in extensions.read_manifest(pasta)


@pytest.fixture(
    params=[OSError(28, "No space left on device"), PermissionError(13, "Permission denied")],
    ids=["disco-cheio", "sem-permissao"],
)
def chaves_sem_gravar(request, monkeypatch):
    gravar = Path.write_text

    def falhar(self, *args, **kwargs):
        if self.name.startswith("extension-keys.json"):
            raise request.param
        return gravar(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", falhar)


def test_adicionar_sem_conseguir_gravar_a_chave_avisa_e_nao_muda_o_perfil(app_client, tmp_path, chaves_sem_gravar):
    profile = new_profile(app_client)
    pasta = make_extension(tmp_path / "origem", "Sem Key")

    resp = add(app_client, profile["id"], pasta)

    assert resp.status_code == 400
    assert "Não consegui guardar a chave da extensão" in resp.json()["detail"]
    assert db.get_profile(profile["id"])["extension_paths"] == []
    copias = extensions.profile_home(profile["id"]) / "extensions"
    assert not copias.exists() or not any(copias.iterdir())


def test_subida_sem_conseguir_gravar_a_chave_mantem_o_caminho_e_avisa(tmp_db: Path, tmp_path: Path, chaves_sem_gravar):
    pasta = make_extension(tmp_path / "origem", "Sem Key")
    perfil = db.create_profile(name="Loja 1")
    db.update_profile(perfil["id"], extension_paths=[str(pasta)])
    perfil["extension_paths"] = [str(pasta)]

    avisos = subida_extensoes.copiar_para_dentro(perfil)

    assert db.get_profile(perfil["id"])["extension_paths"] == [str(pasta)]
    assert avisos == [f"Loja 1: não consegui copiar estas pastas de extensão para dentro do perfil: {pasta}."]


def test_falha_no_meio_da_gravacao_nao_apaga_as_chaves_ja_guardadas(tmp_db: Path, tmp_path: Path, monkeypatch):
    primeira = make_extension(tmp_path / "primeira", "Primeira")
    chave = extensions.folder_key(primeira)
    arquivo = Path(db.DATA_DIR) / "extension-keys.json"
    antes = arquivo.read_text(encoding="utf-8")
    gravar = Path.write_text

    def cortar_no_meio(self, data, *args, **kwargs):
        if self.name.startswith("extension-keys.json"):
            gravar(self, data[: len(data) // 2], *args, **kwargs)
            raise OSError(28, "No space left on device")
        return gravar(self, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", cortar_no_meio)
    with pytest.raises(extensions.ExtensionError):
        extensions.folder_key(make_extension(tmp_path / "segunda", "Segunda"))

    assert arquivo.read_text(encoding="utf-8") == antes
    assert json.loads(antes) == {str(primeira.resolve()): chave}
    assert [p.name for p in arquivo.parent.iterdir() if p.name.startswith("extension-keys")] == ["extension-keys.json"]
