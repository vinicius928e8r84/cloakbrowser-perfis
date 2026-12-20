#!/bin/bash
set -euo pipefail

USO="Uso: scripts/chromium/construir_macos.sh [pasta do build]
Baixa e compila o Chromium da receita (scripts/chromium/README.md) e monta o pacote.
A pasta padrão é a variável CHROMIUM_PASTA ou, sem ela, ~/chromium. Ela fica fora do repo."
ENDERECO_DEPOT_TOOLS=https://chromium.googlesource.com/chromium/tools/depot_tools.git
ENDERECO_CHROMIUM=https://chromium.googlesource.com/chromium/src.git

parar() {
    printf 'Parei: %s\n' "$1" >&2
    exit 1
}

case "${1:-}" in
    -h|--help) printf '%s\n' "$USO"; exit 0 ;;
esac
[ "$(uname -s)" = Darwin ] || parar "este script compila no Mac. No Windows use scripts/chromium/construir_windows.ps1."
case "$(uname -m)" in
    arm64) ALVO=macos-arm64 ;;
    x86_64) ALVO=macos-x64 ;;
    *) parar "processador $(uname -m) fora da receita." ;;
esac
case "$(xcode-select -p 2>/dev/null)" in
    *.app/Contents/Developer) ;;
    *) parar "o Chromium pede o Xcode completo. Instale-o e rode 'sudo xcode-select -s /Applications/Xcode.app'." ;;
esac

REPO=$(cd "$(dirname "$0")/../.." && pwd -P)
PYTHON=$(command -v python3) || parar "falta o python3."
receita() {
    (cd "$REPO" && "$PYTHON" -m scripts.chromium.receita "$@")
}

VERSAO=$(receita valor chromium)
DEPOT_FIXO=$(receita valor depot_tools)
PASTA=${1:-${CHROMIUM_PASTA:-$HOME/chromium}}
mkdir -p "$PASTA"
PASTA=$(cd "$PASTA" && pwd -P)
case "$PASTA/" in
    "$REPO"/*) parar "a pasta do build ($PASTA) fica dentro do repo. Escolha outra; o checkout tem dezenas de GB." ;;
esac
printf 'Chromium %s para %s em %s\n' "$VERSAO" "$ALVO" "$PASTA"

DEPOT="$PASTA/depot_tools"
[ -d "$DEPOT" ] || git clone "$ENDERECO_DEPOT_TOOLS" "$DEPOT"
git -C "$DEPOT" fetch origin
git -C "$DEPOT" checkout --detach "${DEPOT_FIXO:-origin/main}"
DEPOT_USADO=$(git -C "$DEPOT" rev-parse HEAD)
export DEPOT_TOOLS_UPDATE=0
export PATH="$DEPOT:$PATH"
[ ! -x "$DEPOT/ensure_bootstrap" ] || "$DEPOT/ensure_bootstrap"

SRC="$PASTA/src"
cd "$PASTA"
[ -f .gclient ] || gclient config --name src --unmanaged "$ENDERECO_CHROMIUM"
[ -d "$SRC" ] || git clone --depth 1 --branch "$VERSAO" "$ENDERECO_CHROMIUM" "$SRC"
git -C "$SRC" rev-parse --verify --quiet "refs/tags/$VERSAO" >/dev/null || git -C "$SRC" fetch --depth 1 origin tag "$VERSAO"
if [ "$(git -C "$SRC" rev-parse HEAD)" != "$(git -C "$SRC" rev-parse "refs/tags/$VERSAO^{commit}")" ]; then
    parar "$SRC não está na versão $VERSAO da receita. A receita não troca a versão do navegador; use uma pasta nova."
fi
gclient sync -D --no-history

receita aplicar "$SRC"
receita args "$ALVO" "$SRC/out/Manager"
cd "$SRC"
gn gen out/Manager
autoninja -C out/Manager chrome

PACOTE="$PASTA/pacote/chromium-$VERSAO-$ALVO"
rm -rf "$PACOTE"
mkdir -p "$PACOTE"
ditto "$SRC/out/Manager/Chromium.app" "$PACOTE/Chromium.app"

CONFERENCIA=0
receita conferir "$ALVO" "$PACOTE" || CONFERENCIA=$?
[ "$CONFERENCIA" -ne 1 ] || parar "o pacote em $PACOTE não bate com o sha256 da receita."

printf '\nPacote: %s\n' "$PACOTE"
printf 'depot_tools usado: %s\n' "$DEPOT_USADO"
[ -n "$DEPOT_FIXO" ] || printf 'Fixe esse commit em scripts/chromium/receita.json (depot_tools) para o próximo build repetir este.\n'
printf 'Para o Manager usar este navegador: CLOAKBROWSER_BINARY_PATH=%s\n' "$PACOTE/Chromium.app/Contents/MacOS/Chromium"
