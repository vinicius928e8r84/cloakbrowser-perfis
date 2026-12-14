from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import chaveiro, entrada, mac_settings, servidor_routes, settings_store, subdivisoes_perfis
from backend import database as db
from backend.servidor_transporte import TransporteLocal


def dados_de_perfil_compartilhado(nome: str) -> dict:
    with db.get_db() as conn:
        _, sub = subdivisoes_perfis.pasta_local(conn, "Equipe", "2026-01-01")
        conn.commit()
    return {"name": nome, "grupo": "Equipe", "subdivisao": sub}


def criar_perfil_com_arquivos(client, arquivos: dict[str, bytes]) -> tuple[str, Path]:
    resposta = client.post("/api/profiles", json={"name": "Perfil de teste"})
    assert resposta.status_code == 201
    perfil = resposta.json()
    raiz = Path(perfil["user_data_dir"])
    escrever(raiz, arquivos)
    assert db.get_profile(perfil["id"])
    return perfil["id"], raiz


def escrever(raiz: Path, arquivos: dict[str, bytes]) -> None:
    for relativo, dados in arquivos.items():
        destino = raiz / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(dados)


def ler_arvore(raiz: Path) -> dict[str, bytes]:
    return {
        str(caminho.relative_to(raiz)): caminho.read_bytes()
        for caminho in sorted(raiz.rglob("*"))
        if caminho.is_file()
    }


class DoisMacs:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        self.tmp_path = tmp_path
        self.mp = monkeypatch
        self.servidor = tmp_path / "pasta-do-servidor"
        self.servidor.mkdir()
        self.chaveiros: dict[str, str | None] = {}
        self.falhar_no_chaveiro = False
        self.nome = ""
        monkeypatch.setattr(servidor_routes, "TransporteSftp", lambda *a, **k: TransporteLocal(self.servidor))
        monkeypatch.setattr(chaveiro, "ler_senha", lambda: self.chaveiros.get(self.nome))
        monkeypatch.setattr(chaveiro, "gravar_senha", self._gravar)
        monkeypatch.setattr(entrada, "filevault", lambda: "desligado")

    def _gravar(self, senha: str) -> None:
        if self.falhar_no_chaveiro:
            raise chaveiro.SemChaveiro("O Keychain não deixou guardar a senha do restic.")
        self.chaveiros[self.nome] = senha

    def entrar(self, nome: str, client: TestClient) -> "DoisMacs":
        self.nome = nome
        pasta = self.tmp_path / f"dados-{nome}"
        pasta.mkdir(exist_ok=True)
        self.mp.setattr(db, "DB_PATH", pasta / "profiles.db")
        self.mp.setattr(db, "DATA_DIR", pasta)
        db.init_db()
        self.mp.setattr(settings_store, "_settings_path", lambda: pasta / "settings.json")
        self.mp.setattr(mac_settings, "default_mac_name", lambda: nome)
        aparelho = nome.lower().replace(" ", "-")
        self.mp.setattr(
            servidor_routes,
            "ler_status_da_rede",
            lambda: {"Self": {"HostName": aparelho, "DNSName": f"{aparelho}.exemplo.ts.net."}},
        )
        self.chaveiros.setdefault(nome, None)
        return self

    def configurar_servidor(self, client: TestClient) -> None:
        resposta = client.put("/api/servidor", json={"endereco": "servidor-de-teste", "conta": "arquivos"})
        assert resposta.status_code == 200

    def ligar(self, client: TestClient) -> None:
        assert client.put("/api/compartilhamento", json={"ligado": True}).status_code == 200
