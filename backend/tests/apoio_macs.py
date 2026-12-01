from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend import database as db
from backend import emprestimo, mac_settings, servidor_config, servidor_routes, settings_store, versao_combinada
from backend.pasta_servidor import PastaServidor
from backend.servidor_restic import NAO_VIAJA, Cancelado
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal
from backend.settings_store import load_settings, save_settings
from backend.tests.apoio_servidor import escrever

PERFIL = "11111111-2222-3333-4444-555555555555"


def arvore(raiz: Path) -> dict[str, bytes]:
    return {c.relative_to(raiz).as_posix(): c.read_bytes() for c in sorted(raiz.rglob("*")) if c.is_file()}


def _instante(n: int) -> str:
    return (datetime(2026, 11, 30, 21, 40, tzinfo=timezone.utc) + timedelta(minutes=n)).isoformat()


class ReposFalsos:
    def __init__(self):
        self.repositorios: dict[str, list[dict]] = {}
        self.durante = None
        self.antes_de_enviar = None
        self.falhar_ao_enviar = False
        self.baixou: list[str] = []

    def enviar(self, repositorio, pasta, tags, caminhos=None):
        if self.antes_de_enviar:
            self.antes_de_enviar()
        if self.falhar_ao_enviar:
            raise ErroDeTransporte("fora do ar")
        arquivos = {}
        for caminho in caminhos:
            base = Path(pasta) / caminho
            for arquivo in [base] if base.is_file() else sorted(base.rglob("*")):
                relativo = arquivo.relative_to(pasta).as_posix()
                if arquivo.is_file() and not set(relativo.split("/")) & set(NAO_VIAJA):
                    arquivos[relativo] = arquivo.read_bytes()
        lista = self.repositorios.setdefault(repositorio, [])
        lista.append(
            {"versao": f"v{len(lista) + 1}", "quando": _instante(len(lista)), "tags": list(tags), "arquivos": arquivos}
        )
        return lista[-1]["versao"]

    def versoes(self, repositorio):
        return [
            {"versao": v["versao"], "quando": v["quando"], "tags": v["tags"]}
            for v in self.repositorios.get(repositorio, [])
        ]

    def _versao(self, repositorio, versao):
        return next(v for v in self.repositorios[repositorio] if v["versao"] == versao)

    def baixar_parte(self, repositorio, versao, subpasta, destino, apagar, progresso=None, cancelado=None):
        self.baixou.append(subpasta)
        arquivos = self._versao(repositorio, versao)["arquivos"]
        escolhidos = {k[len(subpasta) + 1 :]: v for k, v in arquivos.items() if k.startswith(subpasta + "/")}
        if self.durante:
            self.durante()
        if cancelado is not None and cancelado():
            raise Cancelado("cancelado")
        if progresso:
            progresso(sum(len(v) for v in escolhidos.values()), 30)
        escrever(destino, escolhidos)

    def ler_arquivo(self, repositorio, versao, caminho):
        return self._versao(repositorio, versao)["arquivos"][caminho.lstrip("/")]


class Macs:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, restic=None):
        self.tmp_path = tmp_path
        self.mp = monkeypatch
        self.servidor = tmp_path / "pasta-do-servidor"
        self.servidor.mkdir()
        self.transporte = TransporteLocal(self.servidor)
        self.restic = restic
        self.nome = ""
        monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: PastaServidor(self.transporte, self.restic))

    def entrar(self, nome: str, ligado: bool = True) -> "Macs":
        self.nome = nome
        pasta = self.tmp_path / f"dados-{nome}"
        pasta.mkdir(exist_ok=True)
        self.mp.setattr(db, "DB_PATH", pasta / "profiles.db")
        self.mp.setattr(db, "DATA_DIR", pasta)
        db.init_db()
        self.mp.setattr(settings_store, "_settings_path", lambda: pasta / "settings.json")
        self.mp.setattr(mac_settings, "default_mac_name", lambda: nome)
        guardado = load_settings()
        servidor_config.gravar(guardado, "servidor-de-teste", "arquivos")
        save_settings(guardado)
        versao_combinada.ligar(ligado)
        if db.get_profile(PERFIL) is None:
            db.create_profile("Perfil", 7, profile_id=PERFIL)
        return self

    @property
    def raiz(self) -> Path:
        return Path(db.user_data_dir_for(PERFIL))

    def trava(self):
        return PastaServidor(self.transporte, None).ler_trava(PERFIL)


async def abrir(em: emprestimo.Emprestimo) -> dict:
    perfil = db.get_profile(PERFIL)
    await em.pegar_e_baixar(perfil)
    return perfil
