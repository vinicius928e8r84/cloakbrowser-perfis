#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export CLOAKBROWSER_MANAGER_DATA_DIR="$(curl -fsS http://127.0.0.1:8181/api/settings | .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["data_dir"])')"
[[ -f "$CLOAKBROWSER_MANAGER_DATA_DIR/profiles.db" ]] || { echo "Abra o painel local antes de continuar."; exit 1; }
exec .venv/bin/python -m backend.primeiro_fundador
