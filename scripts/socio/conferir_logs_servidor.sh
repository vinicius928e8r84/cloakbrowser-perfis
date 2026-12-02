#!/bin/bash
set -u

USO='Uso: conferir_logs_servidor.sh --de INICIO --ate FIM --conta CONTA [--origem IP] [--unidade NOME]... [--arquivo LOG]

  --de, --ate   a "janela (UTC)" do resumo do sócio, como está lá: 2026-01-31T14:05:09Z
  --conta       a conta de arquivos (ou a variável CB_CONTA)
  --origem      endereço do Mac do sócio na rede privada, para ignorar outros aparelhos
  --unidade     unidade do systemd a ler (padrão: tailscaled, ssh e sshd; pode repetir)
  --arquivo     lê este arquivo no lugar do journalctl (saída de: journalctl --utc -o short-iso)
  --folga       segundos a mais antes e depois da janela (padrão 30)
  --sftp        quantas sessões da conta podem terminar sem erro (padrão 1: o teste de SFTP)

Roda no servidor, com quem pode ler o journal. Lê os logs do SSH da rede privada
(tailscaled) e do sshd, só dentro da janela do teste, e diz por linha OK, FALHOU ou
INFO se as recusas apareceram. Só conta linhas: não imprime conta, endereço nem e-mail.
Saída 0 se tudo OK, 1 se algo FALHOU, 3 se faltou registro.'

JANELA_VALIDA='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
CONTA_VALIDA='^[A-Za-z_][A-Za-z0-9_.-]{0,31}$'
ORIGEM_VALIDA='^[0-9A-Fa-f:.]+$'
UNIDADE_VALIDA='^[A-Za-z0-9@._-]+$'

DE=""
ATE=""
CONTA=${CB_CONTA:-}
ORIGEM=""
ARQUIVO=""
FOLGA=30
SFTP_ESPERADOS=1
UNIDADES=""

parar_com_uso() {
    printf '%s\n\n%s\n' "$1" "$USO" >&2
    exit 64
}

while [ $# -gt 0 ]; do
    case "$1" in
        --de) DE=${2:-}; shift 2 ;;
        --ate) ATE=${2:-}; shift 2 ;;
        --conta) CONTA=${2:-}; shift 2 ;;
        --origem) ORIGEM=${2:-}; shift 2 ;;
        --unidade) UNIDADES="$UNIDADES ${2:-}"; shift 2 ;;
        --arquivo) ARQUIVO=${2:-}; shift 2 ;;
        --folga) FOLGA=${2:-}; shift 2 ;;
        --sftp) SFTP_ESPERADOS=${2:-}; shift 2 ;;
        -h|--help) printf '%s\n' "$USO"; exit 0 ;;
        *) parar_com_uso "Opção desconhecida: $1" ;;
    esac
done

[[ "$DE" =~ $JANELA_VALIDA ]] || parar_com_uso "Falta --de, no formato do resumo (2026-01-31T14:05:09Z)."
[[ "$ATE" =~ $JANELA_VALIDA ]] || parar_com_uso "Falta --ate, no formato do resumo (2026-01-31T14:05:09Z)."
[[ "$CONTA" =~ $CONTA_VALIDA ]] || parar_com_uso "Falta a conta de arquivos (--conta ou CB_CONTA), ou ela tem caracteres que não posso usar."
[ -z "$ORIGEM" ] || [[ "$ORIGEM" =~ $ORIGEM_VALIDA ]] || parar_com_uso "A origem tem caracteres que não posso usar."
[[ "$FOLGA" =~ ^[0-9]+$ && "$SFTP_ESPERADOS" =~ ^[0-9]+$ ]] || parar_com_uso "--folga e --sftp são números inteiros."
[ -z "$ARQUIVO" ] || [ -r "$ARQUIVO" ] || parar_com_uso "Não consigo ler o arquivo informado."
UNIDADES=${UNIDADES:- tailscaled ssh sshd}
for unidade in $UNIDADES; do
    [[ "$unidade" =~ $UNIDADE_VALIDA ]] || parar_com_uso "Nome de unidade com caracteres que não posso usar."
done

limite_da_janela() {
    date -u -d "$1 $2 seconds $3" '+%Y-%m-%d %H:%M:%S'
}

INICIO=$(limite_da_janela "$DE" "$FOLGA" ago) || parar_com_uso "Não consegui calcular a janela (preciso do date do Linux)."
FIM=$(limite_da_janela "$ATE" "$FOLGA" "") || parar_com_uso "Não consegui calcular a janela (preciso do date do Linux)."

TMP=$(mktemp -d "${TMPDIR:-/tmp}/cb-logs.XXXXXX") || exit 70
trap 'rm -rf "$TMP"' EXIT

ler_do_journal() {
    local unidade argumentos=""
    command -v journalctl >/dev/null 2>&1 || {
        printf 'Não achei o journalctl; passe --arquivo com os logs.\n' >&2
        return 1
    }
    for unidade in $UNIDADES; do
        argumentos="$argumentos -u $unidade"
    done
    journalctl --no-pager --utc -o short-iso --since "$INICIO" --until "$FIM" $argumentos >"$TMP/log" 2>"$TMP/erro"
}

if [ -n "$ARQUIVO" ]; then
    cp "$ARQUIVO" "$TMP/log"
elif ! ler_do_journal; then
    printf 'O journalctl falhou (falta permissão para ler o journal?): %s\n' "$(head -1 "$TMP/erro" 2>/dev/null)" >&2
    exit 70
fi

ANALISE='
function so_ip(texto) {
    sub(/:[0-9]+$/, "", texto)
    gsub(/[][]/, "", texto)
    return texto
}
function da_origem(ip) { return origem == "" || ip == origem }
{
    carimbo = substr($0, 1, 19)
    sub("T", " ", carimbo)
    if (carimbo < inicio || carimbo > fim) next
    linhas++
    if (match($0, /handling conn: [^ ]+->[^ @]+@/)) {
        trecho = substr($0, RSTART + 15, RLENGTH - 15)
        p = index(trecho, "->")
        resto = substr(trecho, p + 2)
        usuario = substr(resto, 1, length(resto) - 1)
        if (da_origem(so_ip(substr(trecho, 1, p - 1))) && usuario != conta) tentativas_outros++
        next
    }
    if (match($0, /ssh-session\([^)]*\)/)) {
        id = substr($0, RSTART + 12, RLENGTH - 13)
        if (index($0, "handling new SSH connection from") > 0) {
            match($0, /\([0-9A-Fa-f:.]+\) to ssh-user "[^"]*"/)
            achado = substr($0, RSTART, RLENGTH)
            ip = substr(achado, 2, index(achado, ")") - 2)
            usuario = achado
            sub(/^.*ssh-user "/, "", usuario)
            sub(/"$/, "", usuario)
            if (da_origem(ip)) dono[id] = usuario
        } else if (match($0, /Wait: code=[0-9]+/)) {
            codigo[id] = substr($0, RSTART + 11, RLENGTH - 11) + 0
        } else if (index($0, "Session complete") > 0) {
            codigo[id] = 0
        } else if (index($0, "Wait: ") > 0 || index($0, "start failed: ") > 0) {
            if (!(id in codigo)) codigo[id] = 1
        }
        next
    }
    if (match($0, /Accepted [^ ]+ for [^ ]+ from [0-9A-Fa-f:.]+/)) {
        campos = substr($0, RSTART, RLENGTH)
        split(campos, c, " ")
        if (da_origem(c[6])) { if (c[4] == conta) sshd_conta++; else sshd_outros++ }
    } else if (match($0, /Failed [^ ]+ for (invalid user )?[^ ]+ from [0-9A-Fa-f:.]+/)) {
        campos = substr($0, RSTART, RLENGTH)
        n = split(campos, c, " ")
        if (da_origem(c[n]) && c[n - 2] != conta) tentativas_outros++
    }
}
END {
    for (id in dono) {
        if (dono[id] != conta) { aceitas_outros++; continue }
        if (!(id in codigo)) sem_saida++
        else if (codigo[id] == 0) sem_erro++
        else com_erro++
    }
    printf "linhas %d\ncom_erro %d\nsem_erro %d\nsem_saida %d\naceitas_outros %d\n", linhas, com_erro, sem_erro, sem_saida, aceitas_outros + sshd_outros
    printf "tentativas_outros %d\nsshd_conta %d\n", tentativas_outros, sshd_conta
}'

awk -v inicio="$INICIO" -v fim="$FIM" -v conta="$CONTA" -v origem="$ORIGEM" "$ANALISE" "$TMP/log" >"$TMP/contagem"
while read -r nome valor; do
    printf -v "N_$nome" '%s' "$valor"
done <"$TMP/contagem"

FALHAS=0
SEM_REGISTRO=0

dizer() {
    printf '%-8s %s\n' "$1" "$2"
    case "$1" in
        FALHOU) FALHAS=$((FALHAS + 1)) ;;
        SEM) SEM_REGISTRO=$((SEM_REGISTRO + 1)) ;;
    esac
}

printf 'Janela (UTC): %s a %s, com folga de %ss\n' "$DE" "$ATE" "$FOLGA"
printf 'Linhas de log na janela: %s\n\n' "$N_linhas"

if [ "$N_linhas" = 0 ]; then
    dizer FALHOU "nenhum registro na janela: confira a janela, a origem e as unidades lidas"
    exit 1
fi

ENTRARAM=$((N_com_erro + N_sem_erro + N_sem_saida + N_sshd_conta))
if [ "$ENTRARAM" -ge 1 ]; then
    dizer OK "a conta de arquivos entrou ($ENTRARAM sessão(ões))"
else
    dizer FALHOU "a conta de arquivos não aparece como aceita na janela"
fi

if [ "$N_sem_erro" -gt "$SFTP_ESPERADOS" ]; then
    dizer FALHOU "$N_sem_erro sessões da conta terminaram sem erro (esperado: $SFTP_ESPERADOS, o SFTP); um terminal ou comando pode ter rodado"
elif [ "$N_com_erro" -ge 2 ]; then
    dizer OK "terminal e comando remoto recusados ($N_com_erro sessões da conta saíram com erro)"
elif [ "$N_sshd_conta" -ge 1 ] && [ "$N_com_erro" = 0 ]; then
    dizer SEM "o sshd comum não registra o fim da sessão: não dá para confirmar terminal e comando"
else
    dizer FALHOU "só $N_com_erro sessão(ões) da conta saíram com erro; esperava ao menos 2 (terminal e comando)"
fi

if [ "$N_aceitas_outros" -gt 0 ]; then
    dizer FALHOU "$N_aceitas_outros sessão(ões) de outro usuário foram aceitas: alguém entrou como administrador"
elif [ "$N_tentativas_outros" -ge 1 ]; then
    dizer OK "$N_tentativas_outros tentativa(s) com outro usuário (administrador) e nenhuma aceita"
else
    dizer SEM "não vi tentativa com outro usuário na janela: a recusa do administrador não aparece no log"
fi

dizer INFO "repasse de portas: o Tailscale não registra a recusa; vale o resultado das linhas -L e -R do Mac do sócio"

[ "$FALHAS" = 0 ] || exit 1
[ "$SEM_REGISTRO" = 0 ] || exit 3
