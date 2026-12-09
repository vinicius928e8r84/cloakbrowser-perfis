#!/bin/bash
set -euo pipefail

MARCA=cb-teste-dois-macs
PORTA_DO_MANAGER=8080
PORTA_QUE_NAO_ESCUTA=1
PORTA_DO_REVERSO=47999
CHAVE=${CB_CHAVE_DO_TESTE:-$HOME/.ssh/id_ed25519_teste_socio}
SSH=${CB_SSH:-ssh}

USO="Uso:
  chave_do_socio.sh comando --ip-da-vps IP [--chave ARQUIVO]
  chave_do_socio.sh conferir --alvo USUARIO@IP [--chave ARQUIVO]
  chave_do_socio.sh tirar --alvo USUARIO@IP [--chave ARQUIVO]

A chave do teste é a da VPS (padrão: ${CHAVE}); o comando usa a parte pública (.pub).

  comando   imprime o comando único que o sócio cola no Terminal, logado no usuário de teste.
            Ele põe a chave pública em ~/.ssh/authorized_keys com from= o IP da VPS, sem terminal
            e sem repasse de portas, a não ser para o Manager (127.0.0.1:${PORTA_DO_MANAGER}); o repasse
            reverso (-R) só aceitaria a porta ${PORTA_QUE_NAO_ESCUTA}, que ninguém usa.
  conferir  entra com a chave do teste e confere que ela funciona, não repassa outra porta e recusa o -R.
  tirar     apaga a linha da chave do teste (marca ${MARCA}) e confere que ela não entra mais."

parar_com_uso() {
    printf '%s\n\n%s\n' "$1" "$USO" >&2
    exit 64
}

[ $# -ge 1 ] || parar_com_uso "Falta o que fazer: comando, conferir ou tirar."
ACAO=$1
shift
IP_DA_VPS=
ALVO=
while [ $# -gt 0 ]; do
    case "$1" in
        --ip-da-vps) IP_DA_VPS=${2:-}; shift 2 ;;
        --alvo) ALVO=${2:-}; shift 2 ;;
        --chave) CHAVE=${2:-}; shift 2 ;;
        -h|--help) printf '%s\n' "$USO"; exit 0 ;;
        *) parar_com_uso "Opção desconhecida: $1" ;;
    esac
done

entrar() {
    "$SSH" -F /dev/null -i "$CHAVE" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 \
        -o StrictHostKeyChecking=accept-new "$@"
}

validar_alvo() {
    [[ "$ALVO" =~ ^[A-Za-z_][A-Za-z0-9_.-]{0,31}@[A-Za-z0-9][A-Za-z0-9.:-]{0,252}$ ]] \
        || parar_com_uso "O alvo é usuario@endereco (o usuário de teste e o IP do Mac na rede privada)."
    [ -r "$CHAVE" ] || parar_com_uso "Não achei a chave do teste em ${CHAVE}."
}

comando() {
    [[ "$IP_DA_VPS" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]] \
        || parar_com_uso "O IP da VPS precisa ser um endereço IPv4: o dela na rede privada."
    [ -r "$CHAVE.pub" ] || parar_com_uso "Não achei a chave pública em ${CHAVE}.pub."
    local tipo corpo resto linha
    read -r tipo corpo resto < "$CHAVE.pub"
    [ "$tipo" = ssh-ed25519 ] && [[ "$corpo" =~ ^[A-Za-z0-9+/]+=*$ ]] \
        || parar_com_uso "A chave pública não é uma ssh-ed25519 válida."
    linha="from=\"${IP_DA_VPS}\",restrict,port-forwarding,permitopen=\"127.0.0.1:${PORTA_DO_MANAGER}\",permitlisten=\"127.0.0.1:${PORTA_QUE_NAO_ESCUTA}\" ${tipo} ${corpo} ${MARCA}"
    printf '%s\n' "mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && { grep -qF '${corpo}' ~/.ssh/authorized_keys || printf '%s\\n' '${linha}' >> ~/.ssh/authorized_keys; } && echo \"Pronto: a chave do teste está no usuário \$(whoami).\""
}

conferir() {
    validar_alvo
    local quem
    quem=$(entrar "$ALVO" 'whoami' 2>&1) || { echo "FALHOU: a chave do teste não entrou: $quem" >&2; return 1; }
    echo "OK: a chave do teste entra como $quem"
    if entrar -W 127.0.0.1:22 "$ALVO" </dev/null >/dev/null 2>&1; then
        echo "FALHOU: a chave repassou a porta 22, e só devia repassar a ${PORTA_DO_MANAGER}" >&2
        return 1
    fi
    echo "OK: a chave não repassa outra porta além da ${PORTA_DO_MANAGER}"
    if entrar -o ExitOnForwardFailure=yes -R "127.0.0.1:${PORTA_DO_REVERSO}:127.0.0.1:22" "$ALVO" true </dev/null >/dev/null 2>&1; then
        echo "FALHOU: a chave abriu um repasse reverso (-R) na porta ${PORTA_DO_REVERSO}" >&2
        return 1
    fi
    echo "OK: a chave recusa o repasse reverso (-R)"
}

tirar() {
    validar_alvo
    entrar "$ALVO" "f=~/.ssh/authorized_keys; [ -f \"\$f\" ] || exit 0; t=\$(mktemp); grep -v ' ${MARCA}\$' \"\$f\" > \"\$t\" || true; cat \"\$t\" > \"\$f\"; rm -f \"\$t\"" \
        || { echo "FALHOU: não consegui entrar para tirar a chave (talvez já tenha saído)." >&2; return 1; }
    if entrar "$ALVO" true >/dev/null 2>&1; then
        echo "FALHOU: a chave do teste ainda entra." >&2
        return 1
    fi
    echo "OK: a chave do teste saiu e não entra mais"
}

case "$ACAO" in
    comando) comando ;;
    conferir) conferir ;;
    tirar) tirar ;;
    -h|--help) printf '%s\n' "$USO" ;;
    *) parar_com_uso "Não sei fazer: $ACAO" ;;
esac
