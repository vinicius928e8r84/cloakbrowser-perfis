from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import main
from backend.browser_manager import RunningProfile


def _new(client: TestClient, name: str = "Loja BR 07", **fields) -> dict:
    response = client.post("/api/profiles", json={"name": name, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def _names(client: TestClient) -> list[str]:
    return [p["name"] for p in client.get("/api/profiles").json()]


def _upload(client: TestClient, pid: str) -> dict:
    response = client.post(
        f"/api/profiles/{pid}/files",
        content=b"contrato",
        headers={"X-File-Name": "contrato.txt", "Content-Type": "text/plain"},
    )
    assert response.status_code == 201, response.text
    return response.json()



def test_there_is_no_route_that_deletes_a_profile(app_client: TestClient):
    pid = _new(app_client)["id"]
    assert app_client.delete(f"/api/profiles/{pid}").status_code == 405
    assert app_client.get(f"/api/profiles/{pid}").status_code == 200


def test_archiving_keeps_folder_row_tags_and_files(app_client: TestClient, tmp_db: Path):
    created = _new(app_client, tags=[{"tag": "br", "color": "#123456"}])
    pid = created["id"]
    folder = Path(created["user_data_dir"])
    (folder / "Default").mkdir(parents=True)
    (folder / "Default" / "Cookies").write_text("session=abc")
    attached = _upload(app_client, pid)

    response = app_client.post(f"/api/profiles/{pid}/archive")

    assert response.status_code == 200
    assert response.json()["archived_at"]
    assert (folder / "Default" / "Cookies").read_text() == "session=abc"
    assert Path(attached["container_path"]).read_bytes() == b"contrato"
    row = db.get_profile(pid)
    assert row["archived_at"] and row["tags"] == [{"tag": "br", "color": "#123456"}]
    assert [a["id"] for a in db.list_artifacts(pid)] == [attached["id"]]
    assert app_client.get(f"/api/profiles/{pid}/files/{attached['id']}").status_code == 200


def test_archiving_a_running_profile_stops_it_first(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    pid = _new(app_client)["id"]
    monkeypatch.setitem(
        main.browser_mgr.running, pid, MagicMock(spec=RunningProfile, display=100, ws_port=6100)
    )
    stop = AsyncMock(side_effect=lambda p: main.browser_mgr.running.pop(p, None))
    monkeypatch.setattr(main.browser_mgr, "stop", stop)

    assert app_client.post(f"/api/profiles/{pid}/archive").status_code == 200
    stop.assert_called_once_with(pid)


def test_archiving_an_unknown_profile_is_404(app_client: TestClient):
    assert app_client.post("/api/profiles/nope/archive").status_code == 404
    assert app_client.post("/api/profiles/nope/unarchive").status_code == 404



def test_an_archived_profile_does_not_open_or_change(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    pid = _new(app_client)["id"]
    launch = AsyncMock()
    monkeypatch.setattr(main.browser_mgr, "launch", launch)
    app_client.post(f"/api/profiles/{pid}/archive")

    assert app_client.post(f"/api/profiles/{pid}/launch").status_code == 409
    launch.assert_not_called()
    assert app_client.put(f"/api/profiles/{pid}", json={"notes": "x"}).status_code == 409
    assert app_client.post(f"/api/profiles/{pid}/reset").status_code == 409
    assert app_client.post(f"/api/profiles/{pid}/duplicate").status_code == 409
    upload = app_client.post(f"/api/profiles/{pid}/files", content=b"x", headers={"X-File-Name": "a"})
    assert upload.status_code == 409
    assert app_client.get(f"/api/profiles/{pid}").json()["notes"] is None


async def test_automatic_launch_skips_archived_profiles(
    tmp_db: Path, monkeypatch: pytest.MonkeyPatch
):
    kept = db.create_profile("Fica", auto_launch=True)
    gone = db.create_profile("Arquivado", auto_launch=True)
    db.archive_profile(gone["id"])
    opened: list[str] = []

    async def fake_launch(profile):
        opened.append(profile["id"])

    monkeypatch.setattr(main.browser_mgr, "launch", fake_launch)
    await main.browser_mgr.auto_launch_all()

    assert opened == [kept["id"]]



def test_list_marks_archived_and_unarchive_returns_to_the_same_place(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    ids = [_new(app_client, name)["id"] for name in ("A", "B", "C")]
    app_client.post("/api/profiles/reorder", json={"ordered_ids": ids})

    app_client.post(f"/api/profiles/{ids[1]}/archive")
    listed = {p["id"]: p for p in app_client.get("/api/profiles").json()}
    assert listed[ids[1]]["archived_at"] and listed[ids[0]]["archived_at"] is None

    back = app_client.post(f"/api/profiles/{ids[1]}/unarchive")
    assert back.status_code == 200 and back.json()["archived_at"] is None
    assert _names(app_client) == ["A", "B", "C"]
    monkeypatch.setattr(
        main.browser_mgr, "launch", AsyncMock(return_value=RunningProfile(ids[1], MagicMock(), 53123))
    )
    assert app_client.post(f"/api/profiles/{ids[1]}/launch").status_code == 200



def test_creating_a_repeated_name_is_refused_in_portuguese(app_client: TestClient):
    _new(app_client)
    response = app_client.post("/api/profiles", json={"name": "  loja br 07 "})
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "message": "Já existe um perfil chamado Loja BR 07.",
        "archived_profile": None,
    }
    assert _names(app_client) == ["Loja BR 07"]


def test_an_archived_name_is_refused_with_the_way_to_unarchive_it(app_client: TestClient):
    pid = _new(app_client)["id"]
    app_client.post(f"/api/profiles/{pid}/archive")

    response = app_client.post("/api/profiles", json={"name": "Loja BR 07"})

    assert response.status_code == 409
    assert response.json()["detail"] == {
        "message": "Já existe um perfil arquivado chamado Loja BR 07.",
        "archived_profile": {"id": pid, "name": "Loja BR 07"},
    }
    assert len(app_client.get("/api/profiles").json()) == 1


def test_renaming_to_a_taken_name_is_refused_but_keeping_your_own_is_fine(app_client: TestClient):
    _new(app_client, "A")
    other = _new(app_client, "B")["id"]

    assert app_client.put(f"/api/profiles/{other}", json={"name": "A"}).status_code == 409
    assert app_client.put(f"/api/profiles/{other}", json={"name": "B", "notes": "n"}).status_code == 200
    assert app_client.put(f"/api/profiles/{other}", json={"name": "B 2"}).status_code == 200


def test_duplicating_twice_gives_two_different_names(app_client: TestClient):
    pid = _new(app_client, "Src")["id"]
    first = app_client.post(f"/api/profiles/{pid}/duplicate").json()["name"]
    second = app_client.post(f"/api/profiles/{pid}/duplicate").json()["name"]
    assert (first, second) == ("Src (copy)", "Src (copy 2)")


_BEFORE_ARCHIVE = """
    CREATE TABLE profiles_old AS SELECT id, name, fingerprint_seed, proxy, timezone, locale,
        screen_width, screen_height, gpu_family, humanize, human_preset, geoip, clipboard_sync,
        auto_launch, color_scheme, launch_args, extension_paths, allow_3p_cookies, search_engine,
        capture_preview, restore_session, transparent_proxy, portable_cookies, notes,
        user_data_dir, created_at, updated_at, sort_order FROM profiles;
    DROP TABLE profiles;
    ALTER TABLE profiles_old RENAME TO profiles;
"""


def test_migration_adds_the_column_without_losing_anything_and_repeated_names_still_open(
    app_client: TestClient, tmp_db: Path, monkeypatch: pytest.MonkeyPatch
):
    first = db.create_profile("Repetido", tags=[{"tag": "br"}], notes="nota")
    second = db.create_profile("Repetido")
    attached = db.create_artifact("art1", first["id"], "a.txt", 3)
    with db.get_db() as conn:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.executescript(_BEFORE_ARCHIVE)
        conn.commit()
        assert "archived_at" not in {r[1] for r in conn.execute("PRAGMA table_info(profiles)")}

    db.init_db()

    for before in (first, second):
        after = db.get_profile(before["id"])
        assert after == {**before, "archived_at": None}
    assert db.get_artifact(first["id"], attached["id"]) is not None
    launch = AsyncMock(return_value=RunningProfile(second["id"], MagicMock(), 53123))
    monkeypatch.setattr(main.browser_mgr, "launch", launch)
    assert app_client.post(f"/api/profiles/{second['id']}/launch").status_code == 200
    kept_name = app_client.put(f"/api/profiles/{first['id']}", json={"name": "Repetido", "notes": "outra"})
    assert kept_name.status_code == 200


def test_an_archived_profile_does_not_gain_or_lose_extensions(app_client: TestClient):
    source = _new(app_client, "Origem")["id"]
    pid = _new(app_client)["id"]
    app_client.post(f"/api/profiles/{pid}/archive")
    entry = "extensions/x"

    for path, body in (
        ("", {"folder": "/tmp/nao-existe"}),
        ("/update", {"entry": entry, "folder": "/tmp/nao-existe"}),
        ("/remove", {"entry": entry}),
    ):
        response = app_client.post(f"/api/profiles/{pid}/extensions{path}", json=body)
        assert response.status_code == 409, path
        assert "arquivado" in response.json()["detail"]
    copy = app_client.post(f"/api/profiles/{source}/extensions/copy", json={"entry": entry, "profile_ids": [pid]})
    assert copy.status_code == 200
    assert [(r["profile_id"], r["result"]) for r in copy.json()] == [(pid, "falhou")]
    assert "arquivado" in copy.json()[0]["mensagem"]
    assert app_client.get(f"/api/profiles/{pid}").json()["extension_paths"] == []


def test_exclusao_permanente_exige_lixeira_e_remove_arquivos(app_client, tmp_db):
    perfil = _new(app_client)
    pid = perfil["id"]
    rota = f"/api/profiles/{pid}/trash"
    assert app_client.delete(rota).status_code == 409
    anexo = Path(_upload(app_client, pid)["container_path"])
    pasta = Path(perfil["user_data_dir"])
    pasta.mkdir(exist_ok=True, parents=True)
    (pasta / "sessao").write_text("teste")
    assert app_client.post(f"/api/profiles/{pid}/archive").status_code == 200
    assert app_client.delete(rota).status_code == 200
    assert db.get_profile(pid) is None
    assert not pasta.exists() and not anexo.exists()


@pytest.mark.asyncio
async def test_expiracao_conta_apenas_a_estadia_atual(tmp_db):
    from datetime import datetime, timedelta, timezone
    from backend import lixeira

    agora = datetime.now(timezone.utc)
    perfis = [db.create_profile(str(n), 123)["id"] for n in range(4)]
    with db.get_db() as conn:
        for pid, dias in zip(perfis, (61, 60, 59, 90)):
            conn.execute("UPDATE profiles SET archived_at=? WHERE id=?", ((agora-timedelta(days=dias)).isoformat(), pid))
        conn.commit()
    db.unarchive_profile(perfis[3])
    await lixeira.verificar(agora)
    assert db.get_profile(perfis[0]) is None
    assert set(perfis[1:]) == {p["id"] for p in db.list_profiles()}


@pytest.mark.asyncio
async def test_exclusao_respeita_restauracao_em_outro_mac(tmp_db, monkeypatch):
    from backend import catalogo, lixeira, servidor_routes
    from backend.pasta_servidor import PastaServidor
    from backend.servidor_transporte import TransporteLocal
    from fastapi import HTTPException

    pasta = PastaServidor(TransporteLocal(tmp_db / "compartilhado"), None)
    monkeypatch.setattr(catalogo, "ligado", lambda: True)
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: pasta)
    monkeypatch.setattr(servidor_routes, "nome_deste_mac", lambda: "Mac teste")
    pid = db.create_profile("Compartilhado", 123)["id"]
    catalogo.publicar(pasta, pid, "Outro Mac")
    db.archive_profile(pid)
    with pytest.raises(HTTPException) as erro:
        await lixeira.apagar(pid)
    assert erro.value.status_code == 409
    catalogo.publicar(pasta, pid, "Outro Mac")
    await lixeira.apagar(pid)
    catalogo.conferir(pasta, lambda _: False)
    assert catalogo.entrada_do_servidor(pasta, pid)["excluido"]
    assert db.get_profile(pid) is None
