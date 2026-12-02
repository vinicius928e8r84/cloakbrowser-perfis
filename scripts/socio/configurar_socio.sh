#!/bin/bash
set -u

AQUI=$(cd "$(dirname "$0")" && pwd)
. "$AQUI/comum.sh"

USO='Uso: configurar_socio.sh --servidor NOME --conta CONTA [--administrador CONTA] [--plano-b] [--sem-teste]

  --servidor       nome do servidor na rede privada (ou a variável CB_SERVIDOR)
  --conta          conta de arquivos do servidor (ou a variável CB_CONTA)
  --administrador  conta de administrador do dono, para o teste provar que é recusada (ou CB_ADMIN)
  --plano-b        o servidor usa o sshd comum com chave, e não o SSH da rede privada:
                   cria uma chave só desta conta e imprime a chave PÚBLICA para mandar ao dono
  --sem-teste      configura e não roda o teste no fim

Prepara este Mac para usar a pasta do servidor, em passos que podem ser repetidos:
1. confere o Tailscale; se faltar, baixa o app oficial, confere a assinatura e o instala;
2. confere que este Mac está na rede privada (se não, diz o que clicar e para);
3. escreve no Manager o endereço do servidor e a conta de arquivos;
4. com --plano-b, cria a chave e o bloco do ~/.ssh/config;
5. roda o teste de acesso e imprime o resumo para mandar ao dono.
Sem --plano-b não existe chave: quem entra é a identidade do Tailscale deste Mac.
Não pede senha de administrador e não liga o compartilhamento do Manager.'

URL_DO_TAILSCALE='https://pkgs.tailscale.com/stable/Tailscale-latest-macos.zip'
EQUIPE_DO_TAILSCALE='W5364U7YZB'
ARQUIVO_DA_CHAVE="$HOME/.ssh/cloakbrowser_arquivos_ed25519"
MARCA_INICIO='# >>> cloakbrowser arquivos (gerado por configurar_socio.sh) >>>'
MARCA_FIM='# <<< cloakbrowser arquivos <<<'
PASTA_DO_MANAGER="$HOME/Library/Application Support/CloakBrowser Manager"

SERVIDOR=${CB_SERVIDOR:-}
CONTA=${CB_CONTA:-}
ADMIN=${CB_ADMIN:-}
PLANO_B=0
COM_TESTE=1

while [ $# -gt 0 ]; do
    case "$1" in
        --servidor) SERVIDOR=${2:-}; shift 2 ;;
        --conta) CONTA=${2:-}; shift 2 ;;
        --administrador) ADMIN=${2:-}; shift 2 ;;
        --plano-b) PLANO_B=1; shift ;;
        --sem-teste) COM_TESTE=0; shift ;;
        -h|--help) printf '%s\n' "$USO"; exit 0 ;;
        *) parar_com_uso "Opção desconhecida: $1" ;;
    esac
done
validar_servidor_e_conta

TMP=$(mktemp -d "${TMPDIR:-/tmp}/cb-config.XXXXXX") || exit 70
trap 'rm -rf "$TMP"' EXIT
trap 'exit 130' INT TERM

passo() {
    printf '\n== %s\n' "$1"
}

baixar_e_instalar_tailscale() {
    local app
    printf 'O Tailscale não está neste Mac. Baixando o app oficial...\n'
    curl -fsSL --proto '=https' --tlsv1.2 -o "$TMP/tailscale.zip" "$URL_DO_TAILSCALE" || {
        printf 'Não consegui baixar o Tailscale. Confira a internet e rode de novo.\n' >&2
        return 1
    }
    mkdir "$TMP/app"
    ditto -x -k "$TMP/tailscale.zip" "$TMP/app" || {
        printf 'O arquivo baixado não abriu. Rode de novo; se repetir, avise o dono.\n' >&2
        return 1
    }
    app="$TMP/app/Tailscale.app"
    codesign --verify --deep --strict "$app" >/dev/null 2>&1 || {
        printf 'A assinatura do app baixado não confere. Nada foi instalado.\n' >&2
        return 1
    }
    codesign -dv --verbose=2 "$app" 2>&1 | grep -q "^TeamIdentifier=$EQUIPE_DO_TAILSCALE\$" || {
        printf 'O app baixado não é assinado pela Tailscale. Nada foi instalado.\n' >&2
        return 1
    }
    if [ ! -w "$PASTA_DOS_APLICATIVOS" ]; then
        printf 'Este usuário não pode gravar em %s. Peça ao dono para instalar o Tailscale.\n' "$PASTA_DOS_APLICATIVOS" >&2
        return 1
    fi
    ditto "$app" "$PASTA_DOS_APLICATIVOS/Tailscale.app" || return 1
    printf 'Tailscale instalado.\n'
}

pedir_login_do_tailscale() {
    open -a "$PASTA_DOS_APLICATIVOS/Tailscale.app" >/dev/null 2>&1 || open -a Tailscale >/dev/null 2>&1
    cat <<'FIM'

Falta só você entrar no Tailscale. Na janela que abriu:
  1. Se pedir "Permitir VPN" ou "Allow", clique em Permitir (pode pedir sua senha do Mac).
  2. Clique em Entrar (Log in) e entre com a conta que o dono combinou com você.
Quando o ícone do Tailscale aparecer na barra de cima, rode este mesmo comando de novo.
FIM
}

conferir_tailscale() {
    passo "Tailscale"
    TS=$(achar_tailscale || true)
    if [ -z "$TS" ]; then
        baixar_e_instalar_tailscale || return 1
        TS=$(achar_tailscale || true)
        [ -n "$TS" ] || return 1
    else
        printf 'Tailscale encontrado.\n'
    fi
    if tailscale_na_rede "$TS"; then
        printf 'Este Mac está na rede privada.\n'
        return 0
    fi
    pedir_login_do_tailscale
    return 2
}

pasta_de_dados_do_manager() {
    local apontador="$PASTA_DO_MANAGER/pasta-de-dados.json" escolhida
    if [ -f "$apontador" ]; then
        escolhida=$(plutil -extract data_dir raw -o - "$apontador" 2>/dev/null)
        if [ -n "$escolhida" ]; then
            printf '%s\n' "${escolhida/#\~/$HOME}"
            return 0
        fi
    fi
    printf '%s\n' "$PASTA_DO_MANAGER"
}

valor_guardado() {
    plutil -extract "$2" raw -o - "$1" 2>/dev/null
}

gravar_valor() {
    local arquivo=$1 chave=$2 valor=$3
    plutil -replace "$chave" -string "$valor" "$arquivo" 2>/dev/null \
        || plutil -insert "$chave" -string "$valor" "$arquivo"
}

mostrar_o_que_digitar() {
    printf 'Abra o Manager, Configurações › Compartilhamento, e preencha:\n'
    printf '  Endereço do servidor: %s\n  Conta de arquivos: %s\n' "$SERVIDOR" "$CONTA"
}

configurar_manager() {
    local pasta arquivo copia
    passo "Manager"
    if pgrep -f 'CloakBrowser Manager' >/dev/null 2>&1; then
        printf 'O Manager está aberto e poderia desfazer a gravação. Feche-o e rode de novo, ou:\n'
        mostrar_o_que_digitar
        return 0
    fi
    pasta=$(pasta_de_dados_do_manager)
    arquivo="$pasta/settings.json"
    copia="$TMP/settings.json"
    if [ -f "$arquivo" ]; then
        cp "$arquivo" "$copia"
        if ! plutil -lint "$copia" >/dev/null 2>&1 || [ "$(head -c1 "$copia")" != "{" ]; then
            printf 'O arquivo de configurações do Manager não está legível; não mexi nele.\n'
            mostrar_o_que_digitar
            return 0
        fi
    else
        printf '{}' >"$copia"
    fi
    if [ "$(valor_guardado "$copia" servidor_endereco)" = "$SERVIDOR" ] \
        && [ "$(valor_guardado "$copia" servidor_conta)" = "$CONTA" ]; then
        printf 'O Manager já tem o servidor e a conta. Nada a mudar.\n'
        return 0
    fi
    gravar_valor "$copia" servidor_endereco "$SERVIDOR" && gravar_valor "$copia" servidor_conta "$CONTA" || {
        printf 'Não consegui escrever as configurações.\n'
        mostrar_o_que_digitar
        return 0
    }
    if [ "$(head -c1 "$copia")" != "{" ] || [ "$(valor_guardado "$copia" servidor_conta)" != "$CONTA" ]; then
        printf 'A gravação saiu num formato inesperado; não mexi nas configurações.\n'
        mostrar_o_que_digitar
        return 0
    fi
    mkdir -p "$pasta" && cp "$copia" "$arquivo.novo" && mv "$arquivo.novo" "$arquivo" || return 1
    printf 'Servidor e conta gravados nas configurações do Manager.\n'
    printf 'O compartilhamento continua DESLIGADO: quem liga é você, em Configurações › Compartilhamento.\n'
}

bloco_do_ssh_config() {
    printf '%s\n' "$MARCA_INICIO"
    printf 'Host %s\n' "$SERVIDOR"
    printf '    User %s\n' "$CONTA"
    printf '    IdentityFile %s\n' "$ARQUIVO_DA_CHAVE"
    printf '    IdentitiesOnly yes\n'
    printf '%s\n' "$MARCA_FIM"
}

atualizar_ssh_config() {
    local config="$HOME/.ssh/config"
    touch "$config" && chmod 600 "$config"
    awk -v ini="$MARCA_INICIO" -v fim="$MARCA_FIM" '
        $0 == ini { if (pular) exit 3; pular = 1; next }
        $0 == fim { if (!pular) exit 3; pular = 0; next }
        pular { next }
        /^[[:space:]]*$/ { brancas = brancas $0 "\n"; next }
        { printf "%s%s\n", brancas, $0; brancas = "" }
        END { if (pular) exit 3 }
    ' "$config" >"$TMP/ssh_config"
    case $? in
        0) ;;
        3)
            printf 'O ~/.ssh/config tem as linhas "%s" e "%s" fora de par; não mexi nele.\n' "$MARCA_INICIO" "$MARCA_FIM" >&2
            printf 'Abra o arquivo, apague o bloco do cloakbrowser que ficou pela metade e rode de novo.\n' >&2
            return 1 ;;
        *) return 1 ;;
    esac
    [ ! -s "$TMP/ssh_config" ] || printf '\n' >>"$TMP/ssh_config"
    bloco_do_ssh_config >>"$TMP/ssh_config"
    cat "$TMP/ssh_config" >"$config"
}

preparar_chave() {
    passo "Plano B: chave só da conta de arquivos"
    mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
    atualizar_ssh_config || return 1
    if [ -f "$ARQUIVO_DA_CHAVE" ]; then
        printf 'A chave já existe; vou reaproveitar.\n'
    else
        ssh-keygen -q -t ed25519 -N '' -C 'cloakbrowser-arquivos' -f "$ARQUIVO_DA_CHAVE" || return 1
        printf 'Chave criada, sem senha, só para a conta de arquivos.\n'
    fi
    printf 'O ~/.ssh/config usa essa chave só para o servidor informado.\n'
    printf '\nMande ao dono esta chave PÚBLICA (a linha inteira):\n\n'
    cat "$ARQUIVO_DA_CHAVE.pub"
    printf '\n'
}

printf 'Configuração deste Mac para a pasta do servidor\n'

conferir_tailscale
RESULTADO=$?
[ "$RESULTADO" = 0 ] || exit "$RESULTADO"

configurar_manager || exit 1

if [ "$PLANO_B" = 1 ]; then
    preparar_chave || exit 1
else
    passo "Chave"
    printf 'Sem chave para criar nem copiar: o SSH da rede privada reconhece este Mac pelo Tailscale.\n'
fi

[ "$COM_TESTE" = 1 ] || exit 0

passo "Teste de acesso"
ARGUMENTOS_DO_TESTE=(--servidor "$SERVIDOR" --conta "$CONTA")
[ -z "$ADMIN" ] || ARGUMENTOS_DO_TESTE+=(--administrador "$ADMIN")
[ "$PLANO_B" = 0 ] || ARGUMENTOS_DO_TESTE+=(--plano-b)
exec /bin/bash "$AQUI/testar_acesso.sh" "${ARGUMENTOS_DO_TESTE[@]}"
