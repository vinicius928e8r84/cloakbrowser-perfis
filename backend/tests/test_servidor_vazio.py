from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import servidor_routes
from backend.servidor_transporte import TransporteSftp

from .apoio_servidor import DoisMacs
from .sftp_sobre_pasta import SftpSobrePasta

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


@pytest.fixture()
def mac_a(app_client: TestClient, tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    macs = DoisMacs(tmp_path, monkeypatch)
    raiz = tmp_path / "servidor-vazio" / "cloakbrowser"
    raiz.parent.mkdir()
    sftp = SftpSobrePasta(raiz)
    monkeypatch.setattr(
        servidor_routes, "TransporteSftp", lambda *a, **k: TransporteSftp(*a, executar=sftp, **k)
    )
    macs.entrar("Mac A", app_client)
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    return raiz


def test_o_primeiro_mac_entra_num_servidor_vazio_e_aparece_na_lista(app_client: TestClient, mac_a: Path):
    assert app_client.post("/api/entrada/senha").json() == {"papel": "primeiro"}
    assert app_client.post("/api/entrada/concluir").status_code == 200
    conferido = app_client.post("/api/compartilhamento/conferir").json()
    assert conferido["servidor"] is True, conferido
    assert [m["nome"] for m in conferido["macs"]] == ["Mac A"]
    assert len(list((mac_a / "comum" / "macs").iterdir())) == 1
