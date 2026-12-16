#!/usr/bin/env bash
set -euo pipefail
cd /opt/clocap-portal
set -a
source /etc/clocap-portal/comum
set +a
exec runuser --preserve-environment -u clocapweb -- /opt/clocap-portal/venv/bin/python -m backend.nuvem.operacao "$@"
