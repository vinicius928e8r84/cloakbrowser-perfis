#!/bin/bash

ENDERECO_VALIDO='^[A-Za-z0-9][A-Za-z0-9._:-]{0,252}$'
CONTA_VALIDA='^[A-Za-z_][A-Za-z0-9_.-]{0,31}$'
CLIENTE_DO_APP='Tailscale.app/Contents/MacOS/Tailscale'
PASTA_DOS_APLICATIVOS=${CB_APLICATIVOS:-/Applications}
ERRO_DE_REDE='timed out|Could not resolve|No route to host|Network is unreachable|Connection refused|Host is down|Name or service not known|nodename nor servname'

parar_com_uso() {
    printf '%s\n' "$1" >&2
    printf '\n%s\n' "$USO" >&2
    exit 64
}

validar_servidor_e_conta() {
    [ -n "$SERVIDOR" ] || parar_com_uso "Falta o nome do servidor (--servidor ou a variável CB_SERVIDOR)."
    [ -n "$CONTA" ] || parar_com_uso "Falta a conta de arquivos (--conta ou a variável CB_CONTA)."
    [[ "$SERVIDOR" =~ $ENDERECO_VALIDO ]] || parar_com_uso "O nome do servidor tem caracteres que não posso usar."
    [[ "$CONTA" =~ $CONTA_VALIDA ]] || parar_com_uso "A conta de arquivos tem caracteres que não posso usar."
    if [ -n "$ADMIN" ] && ! [[ "$ADMIN" =~ $CONTA_VALIDA ]]; then
        parar_com_uso "A conta de administrador tem caracteres que não posso usar."
    fi
}

agora_utc() {
    date -u +%Y-%m-%dT%H:%M:%SZ
}

achar_tailscale() {
    local candidato
    for candidato in "$(command -v tailscale 2>/dev/null)" \
        "$PASTA_DOS_APLICATIVOS/$CLIENTE_DO_APP" "$HOME/Applications/$CLIENTE_DO_APP"; do
        if [ -n "$candidato" ] && [ -x "$candidato" ]; then
            printf '%s\n' "$candidato"
            return 0
        fi
    done
    return 1
}

tailscale_na_rede() {
    "$1" status --json 2>/dev/null | grep -Eq '"BackendState": *"Running"'
}

escapar_para_sed() {
    printf '%s' "$1" | sed 's/[][\.*^$/|]/\\&/g'
}

mascarar() {
    local texto passos="" valor
    texto=$(cat)
    for valor in "$SERVIDOR" "$CONTA" "${ADMIN:-}"; do
        if [ -n "$valor" ]; then
            passos="$passos -e s/$(escapar_para_sed "$valor")/<oculto>/g"
        fi
    done
    printf '%s\n' "$texto" | sed -E $passos \
        -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+/<e-mail>/g' \
        -e 's/[A-Za-z0-9.-]+\.ts\.net/<oculto>/g' \
        -e 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/<ip>/g'
}

primeira_linha_mascarada() {
    local arquivo=$1 linha
    linha=$(grep -v '^[[:space:]]*$' "$arquivo" 2>/dev/null | head -1 | cut -c1-110)
    printf '%s\n' "$linha" | mascarar
}

com_limite() {
    local segundos=$1 entrada=$2 saida=$3 pid vigia rc
    shift 3
    rm -f "$saida.estourou"
    "$@" <"$entrada" >"$saida" 2>&1 &
    pid=$!
    ( sleep "$segundos"; : >"$saida.estourou"; kill "$pid"; sleep 1; kill -9 "$pid" ) >/dev/null 2>&1 &
    vigia=$!
    wait "$pid" 2>/dev/null
    rc=$?
    kill "$vigia" >/dev/null 2>&1
    wait "$vigia" >/dev/null 2>&1
    if [ -e "$saida.estourou" ]; then
        return 124
    fi
    return "$rc"
}
