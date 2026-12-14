from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .atualizacao_release import AtualizacaoRecusada, versao_valida

NOME_DO_APP = "CloakBrowser Manager.app"
IDENTIFICADOR = "dev.cloakbrowser.manager"
PORTA = 8080
PASTA_DE_TRABALHO = ".atualizacao-do-manager"

TROCAR = r"""#!/bin/bash
PID="$1"; APP="$2"; NOVA="$3"; ANTIGA="$4"; PORTA="$5"; SAUDE="${6:-60}"; ESPERA="${7:-40}"
for _ in $(seq 1 "$ESPERA"); do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
if kill -0 "$PID" 2>/dev/null; then
  kill -TERM "$PID" 2>/dev/null
  for _ in $(seq 1 "$ESPERA"); do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
  kill -KILL "$PID" 2>/dev/null
fi
rm -rf "$ANTIGA"
if ! mv "$APP" "$ANTIGA"; then open "$APP"; exit 1; fi
if ! mv "$NOVA" "$APP"; then mv "$ANTIGA" "$APP"; open "$APP"; exit 1; fi
open "$APP"
for I in $(seq 1 "$SAUDE"); do
  if curl -fsS "http://127.0.0.1:$PORTA/api/health" >/dev/null 2>&1; then rm -rf "$ANTIGA"; exit 0; fi
  if [ $((I % 5)) -eq 0 ] && ! pgrep -f "$APP/Contents/MacOS" >/dev/null 2>&1; then open "$APP"; fi
  sleep 1
done
pkill -f "$APP/Contents/MacOS" 2>/dev/null
sleep 2
mv "$APP" "$NOVA.falhou" && mv "$ANTIGA" "$APP"
open "$APP"
exit 2
"""


def rodar(args: list[str], limite: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=limite, check=False)


def app_instalado(executavel: str | None = None, congelado: bool | None = None, sistema: str | None = None) -> Path | None:
    if (sistema or sys.platform) != "darwin":
        return None
    if not (getattr(sys, "frozen", False) if congelado is None else congelado):
        return None
    caminho = Path(executavel or sys.executable).resolve()
    for pai in caminho.parents:
        if pai.suffix == ".app":
            return pai
    return None


def conferir_instalacao(app: Path) -> None:
    if "AppTranslocation" in str(app) or str(app).startswith("/Volumes/"):
        raise AtualizacaoRecusada(
            "O Manager está rodando de fora da pasta Applications. Arraste o app para Applications, "
            "abra de lá, e a atualização sozinha passa a funcionar."
        )
    if not os.access(app.parent, os.W_OK):
        raise AtualizacaoRecusada(
            f"O Manager não tem permissão para trocar o app em {app.parent}. "
            "Instale o app numa pasta em que este usuário possa escrever, como Applications."
        )


def pasta_de_trabalho(app: Path) -> Path:
    return app.parent / PASTA_DE_TRABALHO


def pasta_do_app_novo(app: Path, versao: str) -> Path:
    return pasta_de_trabalho(app) / f"nova-{versao}"


def app_novo(app: Path, versao: str) -> Path:
    return pasta_do_app_novo(app, versao) / NOME_DO_APP


def ja_falhou(app: Path, versao: str) -> bool:
    return Path(f"{app_novo(app, versao)}.falhou").exists()


def limpar_restos(app: Path, manter: str | None = None) -> None:
    pasta = pasta_de_trabalho(app)
    if not pasta.is_dir():
        return
    guardar = f"nova-{manter}" if manter else None
    for item in pasta.iterdir():
        if item.name == guardar or item.name.startswith("trocar."):
            continue
        shutil.rmtree(item, ignore_errors=True)
        item.unlink(missing_ok=True)


def _falhou(passo: str, feito: subprocess.CompletedProcess) -> AtualizacaoRecusada:
    detalhe = (feito.stderr or feito.stdout or "").strip().splitlines()[-1:] or [""]
    return AtualizacaoRecusada(f"Não consegui {passo} do Manager novo ({detalhe[0]}). Não atualizo.", definitiva=True)


def extrair_do_dmg(dmg: Path, destino: Path, executar=rodar) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(destino, ignore_errors=True)
    ponto = Path(tempfile.mkdtemp(prefix="cb-dmg-"))
    montou = False
    try:
        feito = executar(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", str(ponto), str(dmg)])
        if feito.returncode != 0:
            raise _falhou("abrir o arquivo", feito)
        montou = True
        origem = ponto / "Clocap Browser.app"
        if not origem.is_dir():
            origem = ponto / NOME_DO_APP
        if not origem.is_dir():
            raise AtualizacaoRecusada(f"O arquivo do Manager novo não traz {NOME_DO_APP}. Não atualizo.", definitiva=True)
        feito = executar(["ditto", str(origem), str(destino)])
        if feito.returncode != 0:
            shutil.rmtree(destino, ignore_errors=True)
            raise _falhou("copiar o app", feito)
    finally:
        if montou:
            executar(["hdiutil", "detach", "-force", str(ponto)])
        shutil.rmtree(ponto, ignore_errors=True)
    return destino


def _versao_embutida(app: Path) -> str | None:
    for arquivo in app.glob("Contents/**/backend/version.txt"):
        return arquivo.read_text(encoding="utf-8").strip().removeprefix("v")
    return None


def conferir_app(app: Path, versao: str, executar=rodar) -> None:
    if not versao_valida(versao):
        raise AtualizacaoRecusada(f"A versão {versao} não é uma versão do Manager.", definitiva=True)
    try:
        informacoes = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    except (OSError, plistlib.InvalidFileException, ValueError) as erro:
        raise AtualizacaoRecusada("O Manager novo não tem um Info.plist legível. Não atualizo.", True) from erro
    if informacoes.get("CFBundleIdentifier") != IDENTIFICADOR:
        raise AtualizacaoRecusada("O app dentro do arquivo não é o CloakBrowser Manager. Não atualizo.", definitiva=True)
    embutida = _versao_embutida(app)
    if embutida != versao:
        raise AtualizacaoRecusada(
            f"O app novo diz ser a versão {embutida or 'desconhecida'}, e o esperado era {versao}. Não atualizo.",
            definitiva=True,
        )
    feito = executar(["codesign", "--verify", "--deep", "--strict", str(app)])
    if feito.returncode != 0:
        raise _falhou("conferir a assinatura", feito)
    executar(["xattr", "-dr", "com.apple.quarantine", str(app)])


def aplicar(app: Path, nova: Path, pid: int, abrir=subprocess.Popen, porta: int = PORTA, extras: tuple[str, ...] = ()) -> None:
    pasta = pasta_de_trabalho(app)
    pasta.mkdir(parents=True, exist_ok=True)
    roteiro = pasta / "trocar.sh"
    roteiro.write_text(TROCAR, encoding="utf-8")
    roteiro.chmod(0o700)
    registro = (pasta / "trocar.log").open("ab")
    antiga = pasta / "app-antigo"
    abrir(
        ["/bin/bash", str(roteiro), str(pid), str(app), str(nova), str(antiga), str(porta), *extras],
        stdin=subprocess.DEVNULL,
        stdout=registro,
        stderr=registro,
        start_new_session=True,
    )

def trocar_ao_fechar(app: Path, nova: Path) -> None:
    """Troca os dois bundles no mesmo volume. A versão anterior fica no caminho de preparação."""
    import ctypes

    trocar = ctypes.CDLL(None, use_errno=True).renamex_np
    trocar.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    trocar.restype = ctypes.c_int
    rename_swap = 0x00000002
    if trocar(os.fsencode(app), os.fsencode(nova), rename_swap) != 0:
        erro = ctypes.get_errno()
        raise OSError(erro, os.strerror(erro), str(app))
