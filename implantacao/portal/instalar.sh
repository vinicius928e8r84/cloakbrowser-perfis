#!/usr/bin/env bash
set -euo pipefail
umask 027
cd "$(dirname "$0")"
app=/opt/clocap-portal
etc=/etc/clocap-portal
dados=/var/lib/clocap-portal
no="${1:-}"
if (( $# > 1 )) || [[ -n "$no" && ! "$no" =~ ^[a-z0-9-]+\.[a-z0-9-]+\.ts\.net$ ]]; then
    echo "Informe apenas o nome DNS do nó do Tailscale ou execute sem argumentos." >&2
    exit 2
fi
[[ "$(uname -s)" == Linux && "$EUID" == 0 ]] || { echo "Execute na VPS Linux como administrador." >&2; exit 1; }
for bin in python3 systemctl runuser useradd install sha256sum ss curl; do
    command -v "$bin" >/dev/null || { echo "Instale a dependência $bin." >&2; exit 1; }
done
python3 -c 'import sys,venv,ensurepip; assert sys.version_info >= (3,12), "Requer Python 3.12+"'
sha256sum --quiet -c SHA256SUMS
for alvo in "$app" "$etc" "$dados" /etc/systemd/system/clocap-{portal@.service,copia.service,copia.timer}; do
    [[ ! -e "$alvo" && ! -L "$alvo" ]] || { echo "Caminho em uso. Instalação interrompida em $alvo" >&2; exit 1; }
done
if id clocapweb >/dev/null 2>&1 || getent group clocapweb >/dev/null; then
    echo "Identidade clocapweb já existe. Confira o host." >&2
    exit 1
fi
if [[ -n "$(ss -H -ltn 'sport = :19073')" || ( -n "$no" && -n "$(ss -H -ltn 'sport = :19075')" ) ]]; then
    echo "Uma porta solicitada pelo portal está ocupada." >&2
    exit 1
fi
useradd --system --user-group --no-create-home --home-dir "$dados" --shell /usr/sbin/nologin clocapweb
install -d -m 0750 -g clocapweb "$app" "$etc"
install -d -m 0700 -o clocapweb -g clocapweb "$dados"
cp -R backend site "$app/"
chown -R root:clocapweb "$app"
chmod -R u=rwX,g=rX,o= "$app"
python3 -m venv "$app/venv"
"$app/venv/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
chgrp -R clocapweb "$app/venv"
chmod -R g+rX,o-rwx "$app/venv"
install -m 0750 operar.sh "$app/operar.sh"
python3 -c 'import os; open("/etc/clocap-portal/chave","xb").write(os.urandom(32))'
chown clocapweb:clocapweb "$etc/chave"
chmod 0400 "$etc/chave"
cat > "$etc/comum" <<'CONF'
NUVEM_DADOS=/var/lib/clocap-portal
NUVEM_CHAVE=/etc/clocap-portal/chave
NUVEM_SITE=/opt/clocap-portal/site
PYTHONDONTWRITEBYTECODE=1
CONF
cat > "$etc/cliente" <<'CONF'
NUVEM_ORIGEM=https://app.cloacapbrowser.online
NUVEM_MODO=cliente
NUVEM_VIA=servidor
PORTA=19073
CONF
if [[ -n "$no" ]]; then
    echo "NUVEM_OUTRA=https://$no:9443" >> "$etc/cliente"
    cat > "$etc/tailscale" <<CONF
NUVEM_MODO=cliente
NUVEM_VIA=tailscale
NUVEM_ORIGEM=https://$no:9443
NUVEM_OUTRA=https://app.cloacapbrowser.online
PORTA=19075
CONF
fi
install -m 0644 clocap-portal@.service clocap-copia.service clocap-copia.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now clocap-portal@cliente clocap-copia.timer
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 -H 'Host: app.cloacapbrowser.online' http://127.0.0.1:19073/v1/saude
if [[ -n "$no" ]]; then
    systemctl enable --now clocap-portal@tailscale
    curl -fsS --retry 8 --retry-connrefused --retry-delay 1 -H "Host: $no:9443" http://127.0.0.1:19075/v1/saude
fi
echo "Portal local ativo. Siga o roteiro para cadastrar contas, validar backups e publicar."
