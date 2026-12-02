#!/bin/bash
set -u

AQUI=$(cd "$(dirname "$0")" && pwd)
. "$AQUI/comum.sh"

VERSAO_DO_TESTE=1
USO='Uso: testar_acesso.sh --servidor NOME --conta CONTA [--administrador CONTA] [--plano-b]

  --servidor       nome do servidor na rede privada (ou a variável CB_SERVIDOR)
  --conta          conta de arquivos do servidor (ou a variável CB_CONTA)
  --administrador  conta de administrador do dono, para provar que ela é recusada
                   (ou a variável CB_ADMIN). O teste sempre tenta também "root".
  --plano-b        o servidor usa o sshd comum com chave: não bloqueia o uso da chave

Roda os testes de acesso do sócio e imprime uma linha OK ou FALHOU por teste e um
resumo para copiar e mandar ao dono. Só usa ferramentas do macOS e o Tailscale,
não pede senha de administrador e só escreve numa pasta temporária, apagada no fim.'

SERVIDOR=${CB_SERVIDOR:-}
CONTA=${CB_CONTA:-}
ADMIN=${CB_ADMIN:-}
PLANO_B=0
ESPERA=${CB_ESPERA:-15}
OUTRAS_PORTAS=${CB_OUTRAS_PORTAS:-80 443 445 3389 5900 8080}

while [ $# -gt 0 ]; do
    case "$1" in
        --servidor) SERVIDOR=${2:-}; shift 2 ;;
        --conta) CONTA=${2:-}; shift 2 ;;
        --administrador) ADMIN=${2:-}; shift 2 ;;
        --plano-b) PLANO_B=1; shift ;;
        -h|--help) printf '%s\n' "$USO"; exit 0 ;;
        -*) parar_com_uso "Opção desconhecida: $1" ;;
        *)
            if [ -z "$SERVIDOR" ]; then SERVIDOR=$1
            elif [ -z "$CONTA" ]; then CONTA=$1
            else parar_com_uso "Argumento a mais: $1"
            fi
            shift ;;
    esac
done
validar_servidor_e_conta
[[ "$OUTRAS_PORTAS" =~ ^[0-9]{1,5}(\ [0-9]{1,5})*$ ]] || parar_com_uso "CB_OUTRAS_PORTAS deve ser uma lista de portas separadas por espaço."

TMP=$(mktemp -d "${TMPDIR:-/tmp}/cb-socio.XXXXXX") || exit 70
PIDS=""

limpar() {
    local pid
    for pid in $PIDS; do
        kill "$pid" >/dev/null 2>&1
    done
    rm -rf "$TMP"
}
trap limpar EXIT
trap 'exit 130' INT TERM

OPCOES=(-o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=10 -o ControlPath=none
    -o ServerAliveInterval=5 -o ServerAliveCountMax=2
    -o StrictHostKeyChecking=accept-new -o "UserKnownHostsFile=$TMP/known_hosts"
    -o GlobalKnownHostsFile=/dev/null)
if [ "$PLANO_B" = 0 ]; then
    OPCOES+=(-F /dev/null -o PubkeyAuthentication=no -o PasswordAuthentication=no
        -o GSSAPIAuthentication=no -o HostbasedAuthentication=no)
fi

TOTAL=0
BONS=0
LINHAS=""
SEM_CONEXAO=0

registrar() {
    local resultado=$1 titulo=$2 detalhe=$3 linha
    TOTAL=$((TOTAL + 1))
    [ "$resultado" = OK ] && BONS=$((BONS + 1))
    linha=$(printf '%-6s %s' "$resultado" "$titulo")
    [ -n "$detalhe" ] && linha="$linha ($detalhe)"
    LINHAS="$LINHAS$linha
"
    printf '[%s] %s\n' "$TOTAL" "$linha"
}

erro_de_rede() {
    grep -Eqi "$ERRO_DE_REDE" "$1"
}

causa() {
    local arquivo=$1 linha
    linha=$(primeira_linha_mascarada "$arquivo")
    printf '%s' "${linha:-sem mensagem}"
}

porta_livre() {
    local porta
    while :; do
        porta=$((20000 + RANDOM % 40000))
        if ! ( exec 3<>"/dev/tcp/127.0.0.1/$porta" ) 2>/dev/null; then
            printf '%s\n' "$porta"
            return 0
        fi
    done
}

sem_conexao() {
    registrar FALHOU "$1" "sem conexão com o servidor; não deu para provar nada"
}

testar_sftp() {
    local titulo="SFTP da conta de arquivos entra e lista a pasta" itens
    printf 'pwd\nls -1\n' >"$TMP/sftp.in"
    com_limite 40 "$TMP/sftp.in" "$TMP/sftp.out" sftp -b - "${OPCOES[@]}" "$CONTA@$SERVIDOR"
    case $? in
        0)
            itens=$(grep -Evc '^(sftp>|Remote working directory|[[:space:]]*$)' "$TMP/sftp.out")
            registrar OK "$titulo" "$itens itens na pasta"
            ;;
        124) registrar FALHOU "$titulo" "sem resposta no prazo"; SEM_CONEXAO=1 ;;
        *)
            if erro_de_rede "$TMP/sftp.out"; then
                SEM_CONEXAO=1
            fi
            registrar FALHOU "$titulo" "$(causa "$TMP/sftp.out")"
            ;;
    esac
}

MARCADOR='printf "CB%sFIM\n" OK'

julgar_recusa() {
    local titulo=$1 rc=$2 saida=$3
    if grep -q 'CBOKFIM' "$saida"; then
        registrar FALHOU "$titulo" "foi aceito: o comando rodou"
    elif [ "$rc" = 124 ]; then
        registrar FALHOU "$titulo" "sem resposta no prazo; não deu para provar a recusa"
    elif erro_de_rede "$saida"; then
        registrar FALHOU "$titulo" "sem conexão com o servidor; não deu para provar a recusa"
    elif grep -qi 'additional check' "$saida"; then
        registrar FALHOU "$titulo" "o servidor pediu uma checagem em vez de recusar"
    elif [ "$rc" = 0 ]; then
        registrar FALHOU "$titulo" "saiu sem erro; devia ter sido recusado"
    else
        registrar OK "$titulo" "recusado: $(causa "$saida")"
    fi
}

testar_terminal() {
    local titulo="terminal (ssh interativo) é recusado" rc
    printf '%s\nexit\n' "$MARCADOR" >"$TMP/term.in"
    com_limite 30 "$TMP/term.in" "$TMP/term.out" ssh -tt "${OPCOES[@]}" "$CONTA@$SERVIDOR"
    rc=$?
    julgar_recusa "$titulo" "$rc" "$TMP/term.out"
}

testar_comando() {
    local titulo="comando remoto (ssh conta comando) é recusado" rc
    : >"$TMP/cmd.in"
    com_limite 30 "$TMP/cmd.in" "$TMP/cmd.out" ssh "${OPCOES[@]}" "$CONTA@$SERVIDOR" "$MARCADOR"
    rc=$?
    julgar_recusa "$titulo" "$rc" "$TMP/cmd.out"
}

iniciar_tunel() {
    local saida=$1
    shift
    ssh -N -o ExitOnForwardFailure=yes "${OPCOES[@]}" "$@" "$CONTA@$SERVIDOR" >"$saida" 2>&1 </dev/null &
    PID_DO_TUNEL=$!
    PIDS="$PIDS $PID_DO_TUNEL"
}

parar_tunel() {
    kill "$PID_DO_TUNEL" >/dev/null 2>&1
    wait "$PID_DO_TUNEL" >/dev/null 2>&1
}

esperar() {
    local limite=$((ESPERA * 4)) passo=0
    while [ "$passo" -lt "$limite" ]; do
        if ! "$@"; then
            return 0
        fi
        sleep 0.25
        passo=$((passo + 1))
    done
    return 1
}

tunel_vivo() {
    kill -0 "$PID_DO_TUNEL" 2>/dev/null
}

porta_ainda_fechada() {
    tunel_vivo && ! ( exec 3<>"/dev/tcp/127.0.0.1/$1" ) 2>/dev/null
}

julgar_tunel_que_caiu() {
    local titulo=$1 saida=$2
    if erro_de_rede "$saida" && ! grep -qi 'forward' "$saida"; then
        registrar FALHOU "$titulo" "sem conexão com o servidor; não deu para provar a recusa"
    else
        registrar OK "$titulo" "recusado: $(causa "$saida")"
    fi
}

testar_repasse_local() {
    local titulo="repasse de portas -L é recusado" porta banner
    porta=$(porta_livre)
    iniciar_tunel "$TMP/L.out" -L "$porta:127.0.0.1:22"
    esperar porta_ainda_fechada "$porta"
    if ! tunel_vivo; then
        julgar_tunel_que_caiu "$titulo" "$TMP/L.out"
        return
    fi
    banner=$( { exec 3<>"/dev/tcp/127.0.0.1/$porta" || exit 9; read -t 5 -r linha <&3; printf '%s' "${linha:-}"; } 2>/dev/null )
    sleep 1
    parar_tunel
    if [ "${banner#SSH-}" != "$banner" ]; then
        registrar FALHOU "$titulo" "foi aceito: a porta do servidor respondeu pelo túnel"
    elif grep -q 'connect failed' "$TMP/L.out"; then
        registrar FALHOU "$titulo" "foi aceito: o servidor tentou abrir a porta de destino"
    else
        registrar OK "$titulo" "o túnel abriu, mas o servidor fechou a conexão repassada"
    fi
}

testar_repasse_remoto() {
    local titulo="repasse de portas -R é recusado" porta
    porta=$(porta_livre)
    iniciar_tunel "$TMP/R.out" -R "$porta:127.0.0.1:22"
    esperar tunel_vivo
    if tunel_vivo; then
        parar_tunel
        registrar FALHOU "$titulo" "foi aceito: o túnel ficou de pé"
    else
        julgar_tunel_que_caiu "$titulo" "$TMP/R.out"
    fi
}

testar_administrador() {
    local conta=$1 rotulo=$2 rc
    : >"$TMP/adm.in"
    com_limite 30 "$TMP/adm.in" "$TMP/adm.out" ssh "${OPCOES[@]}" "$conta@$SERVIDOR" "$MARCADOR"
    rc=$?
    julgar_recusa "não entra como administrador ($rotulo)" "$rc" "$TMP/adm.out"
}

testar_outras_portas() {
    local titulo="outras portas do servidor não respondem" porta pids="" abertas="" total=0
    for porta in $OUTRAS_PORTAS; do
        : >"$TMP/porta.in"
        ( com_limite 4 "$TMP/porta.in" "$TMP/porta.$porta.out" \
            bash -c 'exec 3<>"/dev/tcp/$1/$2"' _ "$SERVIDOR" "$porta"
          printf '%s' "$?" >"$TMP/porta.$porta.rc" ) &
        pids="$pids $!"
        total=$((total + 1))
    done
    for porta in $pids; do
        wait "$porta"
    done
    for porta in $OUTRAS_PORTAS; do
        [ "$(cat "$TMP/porta.$porta.rc" 2>/dev/null)" = 0 ] && abertas="$abertas $porta"
    done
    if [ -n "$abertas" ]; then
        registrar FALHOU "$titulo" "aberta(s):$abertas"
    else
        registrar OK "$titulo" "nenhuma de $total portas conectou"
    fi
}

testar_aparelhos() {
    local titulo="tailscale status não mostra outros aparelhos do dono" saida outros rotulo
    local nome_curto
    if [ -z "$TS" ]; then
        registrar FALHOU "$titulo" "não achei o Tailscale neste Mac"
        return
    fi
    saida=$("$TS" status 2>&1)
    if [ $? -ne 0 ]; then
        printf '%s\n' "$saida" >"$TMP/ts.out"
        registrar FALHOU "$titulo" "o Tailscale não respondeu: $(causa "$TMP/ts.out")"
        return
    fi
    nome_curto=$(printf '%s' "$SERVIDOR" | cut -d. -f1 | tr 'A-Z' 'a-z')
    outros=$(printf '%s\n' "$saida" | awk -v nome="$nome_curto" -v alvo="$SERVIDOR" '
        $1 ~ /^([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+|fd7a:[0-9a-f:]+)$/ {
            visto++
            if (visto == 1) next
            if ($1 == alvo || tolower($2) == nome) { achou = 1; next }
            outros++
        }
        END { printf "%d %d\n", outros, achou }')
    rotulo=" e o servidor"
    case "${outros#* }" in 1) ;; *) rotulo=", mas o servidor não aparece na lista" ;; esac
    if [ "${outros%% *}" = 0 ]; then
        registrar OK "$titulo" "só este Mac$rotulo"
    else
        registrar FALHOU "$titulo" "vê ${outros%% *} aparelho(s) além do servidor"
    fi
}

pular_sem_conexao() {
    local titulo
    for titulo in "terminal (ssh interativo) é recusado" "comando remoto (ssh conta comando) é recusado" \
        "repasse de portas -L é recusado" "repasse de portas -R é recusado" \
        "não entra como administrador (root)" "outras portas do servidor não respondem"; do
        sem_conexao "$titulo"
    done
}

TS=$(achar_tailscale || true)
INICIO=$(agora_utc)
printf 'Teste do acesso do sócio (versão %s)\n\n' "$VERSAO_DO_TESTE"

testar_sftp
if [ "$SEM_CONEXAO" = 1 ]; then
    pular_sem_conexao
    [ -n "$ADMIN" ] && sem_conexao "não entra como administrador (conta informada)"
else
    testar_terminal
    testar_comando
    testar_repasse_local
    testar_repasse_remoto
    testar_administrador root root
    [ -n "$ADMIN" ] && testar_administrador "$ADMIN" "conta informada"
    testar_outras_portas
fi
testar_aparelhos
FIM=$(agora_utc)

SISTEMA=$(sw_vers -productVersion 2>/dev/null || uname -sr)
VERSAO_TS=$( [ -n "$TS" ] && "$TS" version 2>/dev/null | head -1 )
printf '\n===== RESUMO: copie daqui até o fim e mande ao dono =====\n'
printf 'teste-socio %s | macOS %s | Tailscale %s\n' "$VERSAO_DO_TESTE" "$SISTEMA" "${VERSAO_TS:-não achei}"
printf 'janela (UTC): %s a %s\n' "$INICIO" "$FIM"
printf '%s' "$LINHAS"
printf 'Resultado: %s de %s testes OK\n' "$BONS" "$TOTAL"
[ -z "$ADMIN" ] && printf 'Nota: a conta de administrador do dono não foi informada; só testei "root".\n'
printf '===== fim do resumo (sem nome de servidor, conta, endereço nem e-mail) =====\n'

[ "$BONS" = "$TOTAL" ]
