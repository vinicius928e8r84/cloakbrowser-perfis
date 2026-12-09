#!/bin/bash
set -uo pipefail

USO="Uso, no Mac, pelo SSH: bash -s < retrato.sh > retrato-antes.txt

Imprime um retrato do que o teste dos dois Macs promete não mudar no usuário:
o app e os dados do Manager de uso, o ~/.cloakbrowser (com a subpasta denials à parte),
as pastas do app por id, o authorized_keys sem a linha do teste, os itens do chaveiro
e a pasta do teste. Não imprime segredo nenhum: dos arquivos, só quantos são e um resumo
do conteúdo. Rode antes (passo 0) e depois (limpeza) e compare com diff."

case "${1:-}" in
    -h|--help) printf '%s\n' "$USO"; exit 0 ;;
    "") ;;
    *) printf '%s\n\n%s\n' "Não leva argumentos." "$USO" >&2; exit 64 ;;
esac

ID=dev.cloakbrowser.manager
DADOS="$HOME/Library/Application Support/CloakBrowser Manager"
CACHE="$HOME/.cloakbrowser"
MARCA=cb-teste-dois-macs
SERVICOS=("CloakBrowser Manager: senha do restic" "CloakBrowser Manager: chave da IA" "Chromium Safe Storage")

resumo() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 | cut -c1-16
    else
        sha256sum | cut -c1-16
    fi
}

conteudo() {
    local pasta=$1
    shift
    local quantos soma
    quantos=$(cd "$pasta" && find . -type f "$@" | wc -l | tr -d ' ')
    soma=$(
        cd "$pasta" || exit
        {
            find . -type f "$@" | LC_ALL=C sort
            find . -type f "$@" -print0 | LC_ALL=C sort -z | xargs -0 sh -c 'cat -- "$@" < /dev/null' sh 2>/dev/null
        } | resumo
    )
    printf '%s arquivos, conteúdo %s' "$quantos" "$soma"
}

versao_do_app() {
    local app=$1
    if [ ! -d "$app" ]; then
        echo "não existe"
    elif command -v defaults >/dev/null 2>&1; then
        defaults read "$app/Contents/Info.plist" CFBundleShortVersionString 2>/dev/null || echo "existe, sem versão"
    else
        echo "existe"
    fi
}

existe() {
    [ -e "$1" ] && echo "existe" || echo "não existe"
}

echo "app em /Applications: $(versao_do_app "/Applications/CloakBrowser Manager.app")"
echo "app em ~/Applications: $(versao_do_app "$HOME/Applications/CloakBrowser Manager.app")"

if [ -d "$DADOS" ]; then
    echo "dados de uso: $(conteudo "$DADOS")"
    echo "perfis de uso: $(find "$DADOS/profiles" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
    if [ -f "$DADOS/pasta-de-dados.json" ]; then
        echo "ponteiro da pasta de dados: $(tr -d '\n' < "$DADOS/pasta-de-dados.json")"
    else
        echo "ponteiro da pasta de dados: não existe"
    fi
else
    echo "dados de uso: não existe"
fi

if [ -d "$CACHE" ]; then
    echo "~/.cloakbrowser fora de denials: $(conteudo "$CACHE" -not -path './denials/*')"
    if [ -d "$CACHE/denials" ]; then
        echo "~/.cloakbrowser/denials: $(cd "$CACHE/denials" && find . -mindepth 1 | LC_ALL=C sort | tr '\n' ' ' | sed 's/ $//')"
    else
        echo "~/.cloakbrowser/denials: não existe"
    fi
else
    echo "~/.cloakbrowser: não existe"
fi

for pasta in "Library/Caches/$ID" "Library/WebKit/$ID" "Library/HTTPStorages/$ID" "Library/Preferences/$ID.plist" "Library/Saved Application State/$ID.savedState"; do
    echo "~/$pasta: $(existe "$HOME/$pasta")"
done

if [ -f "$HOME/.ssh/authorized_keys" ]; then
    echo "authorized_keys sem a linha do teste: $(grep -v "$MARCA" "$HOME/.ssh/authorized_keys" | resumo)"
else
    echo "authorized_keys: não existe"
fi

for servico in "${SERVICOS[@]}"; do
    if security find-generic-password -s "$servico" >/dev/null 2>&1; then
        echo "chaveiro: TEM $servico"
    else
        echo "chaveiro: sem $servico"
    fi
done

echo "pasta do teste ~/cb-teste-dois-macs: $(existe "$HOME/cb-teste-dois-macs")"
