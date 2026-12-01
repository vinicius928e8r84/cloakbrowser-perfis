from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from backend import artifacts, emprestimo, servidor_config, servidor_routes, versao_combinada
from backend import database as db
from backend import mac_settings, settings_store
from backend.browser_manager import BrowserManager
from backend.pasta_servidor import PastaServidor
from backend.servidor_restic import NAO_VIAJA, Cancelado
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal
from backend.settings_store import load_settings, save_settings
from backend.tests.apoio_servidor import escrever
from backend.tests.test_browser_manager import NATIVE_RUNTIME, _launch_profile

PERFIL = "11111111-2222-3333-4444-555555555555"


def arvore(raiz: Path) -> dict[str, bytes]:
    return {c.relative_to(raiz).as_posix(): c.read_bytes() for c in sorted(raiz.rglob("*")) if c.is_file()}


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
        lista.append({"versao": f"v{len(lista) + 1}", "quando": str(len(lista)), "arquivos": arquivos})
        return lista[-1]["versao"]

    def versoes(self, repositorio):
        return [{"versao": v["versao"], "quando": v["quando"]} for v in self.repositorios.get(repositorio, [])]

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


@pytest.fixture()
def repos():
    return ReposFalsos()


@pytest.fixture()
def macs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repos: ReposFalsos):
    return Macs(tmp_path, monkeypatch, repos)


async def abrir(em: emprestimo.Emprestimo) -> dict:
    perfil = db.get_profile(PERFIL)
    await em.pegar_e_baixar(perfil)
    return perfil


async def test_desligado_nao_fala_com_o_servidor(macs: Macs, monkeypatch: pytest.MonkeyPatch):
    macs.entrar("Mac A", ligado=False)
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", lambda: pytest.fail("falou com o servidor"))
    em = emprestimo.Emprestimo()

    await abrir(em)
    await em.enviar_e_soltar(PERFIL)

    assert em.andamento(PERFIL) is None


async def test_servidor_fora_do_alcance_recusa_abrir_sem_pegar_a_trava(macs: Macs, monkeypatch: pytest.MonkeyPatch):
    macs.entrar("Mac A")

    def fora(_nome):
        raise ErroDeTransporte("sem rede")

    monkeypatch.setattr(macs.transporte, "criar_pasta", fora)

    with pytest.raises(HTTPException) as erro:
        await abrir(emprestimo.Emprestimo())

    assert erro.value.detail == (
        "Não consegui falar com o servidor, então o perfil não foi aberto. "
        "Confira se a rede privada está ligada e tente de novo."
    )
    assert macs.trava() is None
    assert db.get_profile(PERFIL) is not None


async def test_perfil_em_uso_por_outro_mac_nao_abre(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    await abrir(emprestimo.Emprestimo())
    macs.entrar("Mac B")

    with pytest.raises(HTTPException) as erro:
        await abrir(emprestimo.Emprestimo())

    assert erro.value.status_code == 409
    assert "Mac A" in erro.value.detail
    assert macs.trava().mac == "Mac A"


async def test_dois_managers_a_muda_e_fecha_b_abre_e_ve(macs: Macs, repos: ReposFalsos):
    em_a, em_b = emprestimo.Emprestimo(), emprestimo.Emprestimo()
    macs.entrar("Mac A")
    await abrir(em_a)
    escrever(macs.raiz, {"Default/Cookies": b"v1", "Cache/lixo": b"x", "SingletonLock": b"l"})
    escrever(artifacts.artifact_dir(PERFIL), {"a1/boleto.pdf": b"pdf"})
    db.create_artifact("a1", PERFIL, "boleto.pdf", 3)
    db.update_profile(PERFIL, notes="anotado no A")
    await em_a.enviar_e_soltar(PERFIL)
    assert macs.trava() is None

    macs.entrar("Mac B")
    perfil_b = await abrir(em_b)

    assert arvore(macs.raiz) == {"Default/Cookies": b"v1"}
    assert arvore(artifacts.artifact_dir(PERFIL)) == {"a1/boleto.pdf": b"pdf"}
    assert db.get_artifact(PERFIL, "a1")["name"] == "boleto.pdf"
    assert perfil_b["notes"] == "anotado no A"
    assert macs.trava().mac == "Mac B"


async def test_linha_do_banco_viaja_sem_o_caminho_absoluto(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    await em.enviar_e_soltar(PERFIL)

    arquivos = next(iter(repos.repositorios.values()))[0]["arquivos"]
    texto = arquivos[f"servidor/envio/{PERFIL}/perfil.json"].decode()

    assert "user_data_dir" not in json.loads(texto)["perfil"]
    assert str(db.DATA_DIR) not in texto.replace("\\\\", "\\")
    assert json.loads(texto)["perfil"]["id"] == PERFIL


async def test_abre_direto_quando_a_versao_mais_nova_e_deste_mac(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    await em.enviar_e_soltar(PERFIL)
    repos.baixou.clear()

    await abrir(em)

    assert repos.baixou == []
    assert macs.trava().mac == "Mac A"


async def test_baixa_so_o_que_mudou_e_mostra_o_andamento(macs: Macs, repos: ReposFalsos):
    em_a, em_b = emprestimo.Emprestimo(), emprestimo.Emprestimo()
    macs.entrar("Mac A")
    await abrir(em_a)
    escrever(macs.raiz, {"Default/Cookies": b"v1"})
    await em_a.enviar_e_soltar(PERFIL)
    macs.entrar("Mac B")
    vistos = []
    repos.durante = lambda: vistos.append(em_b.andamento(PERFIL))

    await abrir(em_b)

    assert vistos[0] == {"etapa": "baixando", "baixado": 0, "total": 0}
    assert em_b.andamento(PERFIL)["etapa"] == "abrindo"
    assert em_b.andamento(PERFIL)["total"] > 0


async def test_cancelar_no_download_solta_a_trava(macs: Macs, repos: ReposFalsos):
    em_a, em_b = emprestimo.Emprestimo(), emprestimo.Emprestimo()
    macs.entrar("Mac A")
    await abrir(em_a)
    await em_a.enviar_e_soltar(PERFIL)
    macs.entrar("Mac B")
    repos.durante = lambda: em_b.cancelar(PERFIL)

    with pytest.raises(HTTPException) as erro:
        await abrir(em_b)

    assert erro.value.detail == emprestimo.CANCELADO
    assert macs.trava() is None
    assert db.get_profile(PERFIL) is not None


async def test_fechar_envia_e_so_depois_solta_a_trava(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    durante_o_envio = []
    repos.antes_de_enviar = lambda: durante_o_envio.append(macs.trava())

    await em.enviar_e_soltar(PERFIL)

    assert durante_o_envio[0].mac == "Mac A"
    assert macs.trava() is None


async def test_se_nao_consegue_enviar_a_trava_fica_e_o_mesmo_mac_reabre_sem_baixar(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"so-aqui"})
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)
    assert macs.trava().mac == "Mac A"
    repos.falhar_ao_enviar = False

    await abrir(em)

    assert arvore(macs.raiz) == {"Default/Cookies": b"so-aqui"}
    await em.enviar_e_soltar(PERFIL)
    assert macs.trava() is None
    assert next(iter(repos.repositorios.values()))[-1]["arquivos"][f"profiles/{PERFIL}/Default/Cookies"] == b"so-aqui"


async def test_reabrir_sem_lancar_um_perfil_nao_enviado_segura_a_trava(macs: Macs, repos: ReposFalsos):
    macs.entrar("Mac A")
    em = emprestimo.Emprestimo()
    await abrir(em)
    escrever(macs.raiz, {"Default/Cookies": b"so-aqui"})
    repos.falhar_ao_enviar = True
    await em.enviar_e_soltar(PERFIL)
    repos.falhar_ao_enviar = False

    await abrir(em)
    await em.desistir(PERFIL)

    assert macs.trava().mac == "Mac A"
    await abrir(em)
    assert arvore(macs.raiz) == {"Default/Cookies": b"so-aqui"}


async def test_falha_no_download_solta_a_trava_e_nada_e_apagado(macs: Macs, repos: ReposFalsos):
    em_a, em_b = emprestimo.Emprestimo(), emprestimo.Emprestimo()
    macs.entrar("Mac A")
    await abrir(em_a)
    escrever(macs.raiz, {"Default/Cookies": b"v1"})
    await em_a.enviar_e_soltar(PERFIL)
    macs.entrar("Mac B")
    escrever(macs.raiz, {"Default/Cookies": b"antigo", "Cache/x": b"c"})
    versoes_antes = sum(len(v) for v in repos.repositorios.values())

    def quebra():
        raise ErroDeTransporte("caiu")

    repos.durante = quebra
    with pytest.raises(HTTPException):
        await abrir(em_b)

    assert macs.trava() is None
    assert arvore(macs.raiz) == {"Default/Cookies": b"antigo", "Cache/x": b"c"}
    assert db.get_profile(PERFIL) is not None
    assert sum(len(v) for v in repos.repositorios.values()) == versoes_antes


def _gerente(monkeypatch, tmp_path: Path):
    from backend import browser_manager as module

    context = MagicMock(pages=[])
    context.add_init_script = AsyncMock()
    gerente = BrowserManager(NATIVE_RUNTIME)
    gerente._wait_for_cdp = AsyncMock()
    gerente.emprestimo = MagicMock()
    gerente.emprestimo.pegar_e_baixar = AsyncMock()
    gerente.emprestimo.enviar_e_soltar = AsyncMock()
    gerente.emprestimo.desistir = AsyncMock()
    abrir_navegador = AsyncMock(return_value=context)
    monkeypatch.setattr(module, "launch_persistent_context_async", abrir_navegador)
    return gerente, context, abrir_navegador


async def test_o_gerente_pega_a_trava_antes_de_lancar(monkeypatch, tmp_path: Path):
    gerente, _, abrir_navegador = _gerente(monkeypatch, tmp_path)
    ordem = []
    gerente.emprestimo.pegar_e_baixar.side_effect = lambda perfil: ordem.append("pegou")
    abrir_navegador.side_effect = lambda *a, **k: ordem.append("lancou") or MagicMock(pages=[])

    await gerente.launch(_launch_profile(tmp_path))

    assert ordem == ["pegou", "lancou"]


async def test_o_gerente_nao_lanca_se_a_trava_for_recusada(monkeypatch, tmp_path: Path):
    gerente, _, abrir_navegador = _gerente(monkeypatch, tmp_path)
    gerente.emprestimo.pegar_e_baixar.side_effect = HTTPException(409, "em uso")

    with pytest.raises(HTTPException):
        await gerente.launch(_launch_profile(tmp_path))

    abrir_navegador.assert_not_awaited()
    gerente.emprestimo.desistir.assert_awaited_once_with("profile-1")
    assert not gerente.is_active("profile-1")


async def test_fechar_pelo_gerente_envia_depois_de_fechar_o_navegador(monkeypatch, tmp_path: Path):
    gerente, context, _ = _gerente(monkeypatch, tmp_path)
    ordem = []
    context.close = AsyncMock(side_effect=lambda: ordem.append("fechou"))
    gerente.emprestimo.enviar_e_soltar.side_effect = lambda _id: ordem.append("enviou")
    await gerente.launch(_launch_profile(tmp_path))

    await gerente.stop("profile-1")

    assert ordem == ["fechou", "enviou"]


async def test_queda_do_navegador_tambem_envia_e_solta(monkeypatch, tmp_path: Path):
    gerente, context, _ = _gerente(monkeypatch, tmp_path)
    await gerente.launch(_launch_profile(tmp_path))
    quando_fechar = context.on.call_args.args[1]

    await quando_fechar(context)

    gerente.emprestimo.enviar_e_soltar.assert_awaited_once_with("profile-1")


@pytest.mark.skipif(sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows")
async def test_dois_managers_com_o_restic_de_verdade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.servidor_restic import Restic, localizar_restic

    transporte = TransporteLocal(tmp_path / "srv")
    (tmp_path / "srv").mkdir()
    restic = Restic(localizar_restic(), "senha-de-teste", transporte.opcoes_restic(), tmp_path / "cache-restic")
    macs = Macs(tmp_path, monkeypatch, restic)
    macs.transporte = transporte
    em_a, em_b = emprestimo.Emprestimo(), emprestimo.Emprestimo()

    macs.entrar("Mac A")
    await abrir(em_a)
    escrever(macs.raiz, {"Default/Cookies": b"v1", "Cache/lixo": b"x", "SingletonLock": b"l"})
    escrever(artifacts.artifact_dir(PERFIL), {"a1/boleto.pdf": b"pdf"})
    db.create_artifact("a1", PERFIL, "boleto.pdf", 3)

    macs.entrar("Mac B")
    with pytest.raises(HTTPException) as ocupado:
        await abrir(em_b)
    assert "Mac A" in ocupado.value.detail

    macs.entrar("Mac A")
    await em_a.enviar_e_soltar(PERFIL)
    macs.entrar("Mac B")
    escrever(macs.raiz, {"Cache/meu": b"cache-de-b", "velho": b"sobra"})
    await abrir(em_b)

    assert arvore(macs.raiz) == {"Default/Cookies": b"v1", "Cache/meu": b"cache-de-b"}
    assert arvore(artifacts.artifact_dir(PERFIL)) == {"a1/boleto.pdf": b"pdf"}
    assert db.get_artifact(PERFIL, "a1") is not None
    assert macs.trava().mac == "Mac B"


class ProcessoFalso:
    def __init__(self, linhas, codigo=0, travado=False):
        self._linhas, self.codigo, self.travado, self.morto = linhas, codigo, travado, False
        self.stdout = self._saida()

    def _saida(self):
        import time

        yield from self._linhas
        while self.travado and not self.morto:
            time.sleep(0.01)

    def wait(self):
        return -9 if self.morto else self.codigo

    def kill(self):
        self.morto = True


def _restic_com(processo: ProcessoFalso):
    from backend.servidor_restic import Restic

    return Restic(Path("restic"), "s", [], iniciar=lambda *a, **k: processo)


def test_restic_conta_os_bytes_baixados_e_nao_apaga_o_que_nao_viaja(tmp_path: Path):
    status = json.dumps({"message_type": "status", "bytes_restored": 12, "total_bytes": 30})
    visto = []
    comandos = []
    restic = _restic_com(ProcessoFalso([status + "\n"]))
    restic._iniciar = lambda comando, **k: comandos.append(comando) or ProcessoFalso([status + "\n"])

    restic.baixar_parte("repo", "abc", "profiles/x", tmp_path / "d", True, lambda b, t: visto.append((b, t)))

    assert visto == [(12, 30)]
    comando = comandos[0]
    assert "--delete" in comando
    assert all(comando[comando.index(p) - 1] == "--exclude" for p in NAO_VIAJA)


def test_restic_cancelado_mata_o_processo_e_avisa(tmp_path: Path):
    processo = ProcessoFalso([], travado=True)

    with pytest.raises(Cancelado):
        _restic_com(processo).baixar_parte("repo", "abc", "p", tmp_path / "d", False, cancelado=lambda: True)

    assert processo.morto


def test_restic_que_falha_diz_o_motivo(tmp_path: Path):
    from backend.servidor_restic import ErroRestic

    with pytest.raises(ErroRestic, match="sem espaço"):
        _restic_com(ProcessoFalso(["sem espaço\n"], codigo=1)).baixar_parte("repo", "abc", "p", tmp_path / "d", False)
