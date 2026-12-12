#!/bin/bash
set -euo pipefail

CONTA=perfis
PASTA=/srv/perfis
SERVICO=tailscaled-perfis
SOCKET=/run/tailscale-perfis/tailscaled.sock
ESTADO=/var/lib/tailscale-perfis
PORTA_UDP=41642
ETIQUETA=tag:perfis
NOME_NA_REDE=perfis-vps
ARQUIVO_DA_CHAVE=

USO="Uso: servidor_perfis.sh [--chave-arquivo ARQUIVO] [--nome NOME_NA_REDE]

Refaz o servidor dos perfis nesta máquina (precisa de root). Pode rodar de novo: o que já está certo fica como está.

  --chave-arquivo  arquivo com uma chave de entrada do Tailscale de uso único, com a etiqueta ${ETIQUETA}.
                   Só é preciso na primeira vez, quando o aparelho ainda não entrou na rede privada.
  --nome           nome do aparelho na rede privada (padrão: ${NOME_NA_REDE}).

O que faz:
  1. cria a conta de arquivos ${CONTA} sem terminal (shell nologin), com a pasta ${PASTA};
  2. sobe um segundo tailscaled só para o servidor dos perfis, em modo userspace, com estado próprio, sem tocar no tailscaled da máquina;
  3. entra na rede privada com a etiqueta ${ETIQUETA} e liga o SSH do Tailscale, sem repasse de portas."

parar_com_uso() {
    printf '%s\n\n%s\n' "$1" "$USO" >&2
    exit 64
}

while [ $# -gt 0 ]; do
    case "$1" in
        --chave-arquivo) ARQUIVO_DA_CHAVE=${2:-}; shift 2 ;;
        --nome) NOME_NA_REDE=${2:-}; shift 2 ;;
        -h|--help) printf '%s\n' "$USO"; exit 0 ;;
        *) parar_com_uso "Opção desconhecida: $1" ;;
    esac
done

[ "$(id -u)" -eq 0 ] || parar_com_uso "Rode como root."
[[ "$NOME_NA_REDE" =~ ^[a-z0-9][a-z0-9-]{0,62}$ ]] || parar_com_uso "O nome na rede privada só pode ter letras minúsculas, números e hífen."
if [ -n "$ARQUIVO_DA_CHAVE" ] && [ ! -s "$ARQUIVO_DA_CHAVE" ]; then
    parar_com_uso "O arquivo da chave de entrada não existe ou está vazio."
fi

ts() {
    tailscale --socket="$SOCKET" "$@"
}

criar_conta() {
    if ! getent passwd "$CONTA" >/dev/null; then
        useradd --system --create-home --home-dir "$PASTA" --shell /usr/sbin/nologin \
            --comment "conta de arquivos dos perfis (só SFTP)" "$CONTA"
        rm -f "$PASTA/.bash_logout" "$PASTA/.bashrc" "$PASTA/.profile"
        echo "conta ${CONTA}: criada"
    else
        echo "conta ${CONTA}: já existia"
    fi
    [ "$(getent passwd "$CONTA" | cut -d: -f7)" = /usr/sbin/nologin ] || usermod --shell /usr/sbin/nologin "$CONTA"
    install -d -o "$CONTA" -g "$CONTA" -m 700 "$PASTA"
}

texto_do_servico() {
    cat <<UNIDADE
[Unit]
Description=Tailscale (aparelho dos perfis, so SFTP pela conta ${CONTA})
Wants=network-pre.target
After=network-pre.target

[Service]
Environment=TS_SSH_DISABLE_FORWARDING=true
ExecStart=/usr/sbin/tailscaled --state=${ESTADO}/tailscaled.state --socket=${SOCKET} --tun=userspace-networking --port=${PORTA_UDP}
Restart=on-failure
RuntimeDirectory=tailscale-perfis
RuntimeDirectoryMode=0755
StateDirectory=tailscale-perfis
StateDirectoryMode=0700
Type=notify

[Install]
WantedBy=multi-user.target
UNIDADE
}

instalar_servico() {
    local arquivo=/etc/systemd/system/${SERVICO}.service novo
    novo=$(texto_do_servico)
    if [ "$(cat "$arquivo" 2>/dev/null)" != "$novo" ]; then
        printf '%s\n' "$novo" > "$arquivo"
        systemctl daemon-reload
        systemctl enable "$SERVICO" >/dev/null 2>&1
        systemctl restart "$SERVICO"
        echo "serviço ${SERVICO}: instalado e reiniciado"
    else
        systemctl enable "$SERVICO" >/dev/null 2>&1
        systemctl is-active --quiet "$SERVICO" || systemctl start "$SERVICO"
        echo "serviço ${SERVICO}: já estava igual"
    fi
    local tentativa
    for tentativa in 1 2 3 4 5 6 7 8 9 10; do
        [ -S "$SOCKET" ] && ts version >/dev/null 2>&1 && return 0
        sleep 1
    done
    echo "O serviço ${SERVICO} não respondeu em 10 s." >&2
    return 1
}

entrar_na_rede() {
    local estado
    estado=$(ts status --json 2>/dev/null | grep -o '"BackendState": *"[A-Za-z]*"' | head -n1 | sed 's/.*: *"\(.*\)"/\1/')
    if [ "$estado" != Running ]; then
        [ -n "$ARQUIVO_DA_CHAVE" ] || { echo "O aparelho ainda não entrou na rede privada: passe --chave-arquivo." >&2; return 1; }
        ts up --auth-key "file:${ARQUIVO_DA_CHAVE}" --hostname="$NOME_NA_REDE" --ssh --accept-dns=false \
            --accept-routes=false --advertise-tags="$ETIQUETA" --reset >/dev/null
        echo "rede privada: entrou como ${NOME_NA_REDE}"
    else
        ts set --ssh >/dev/null
        echo "rede privada: já estava dentro"
    fi
}

conferir() {
    local prefs
    prefs=$(ts debug prefs)
    printf '%s' "$prefs" | grep -q '"RunSSH": true' || { echo "O SSH do Tailscale não está ligado." >&2; return 1; }
    printf '%s' "$prefs" | grep -q "$ETIQUETA" || { echo "O aparelho não tem a etiqueta ${ETIQUETA}." >&2; return 1; }
    systemctl show -p Environment "$SERVICO" | grep -q 'TS_SSH_DISABLE_FORWARDING=true' || { echo "O repasse de portas não está desligado." >&2; return 1; }
    echo "OK: SSH do Tailscale ligado, etiqueta ${ETIQUETA}, repasse de portas desligado, endereço $(ts ip -4 | head -n1)"
}

criar_conta
instalar_servico
entrar_na_rede
conferir
