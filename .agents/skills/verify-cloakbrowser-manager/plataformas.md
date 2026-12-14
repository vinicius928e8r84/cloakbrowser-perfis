# Where it runs

Part of [`SKILL.md`](./SKILL.md). Read it before running somewhere other than your own Linux shell, and before writing on which system a proof ran.

## GitHub runners

`.github/workflows/verificacao.yml` (name **Verificação**) runs `verificar.py doctor` and `verificar.py provar ci-<system>` (all journeys, test engine) on `ubuntu-latest`, `windows-latest` and `macos-latest`, on PRs that touch `backend/`, `frontend/` or this skill, and by hand (Actions › Verificação › Run workflow). The evidence of each system is the artifact `verificacao-<Linux|Windows|macOS>` (14 days; videos included). Linux runs under `xvfb-run -n 571`, the other two use the runner's desktop.

To quote a CI proof: the job's `RESULTADO:` line, the run URL and the artifact name. The licensed engine never runs there.

## A contributor's machine

Any Mac, Windows or Linux machine with Python 3.12 and Node 24: the one-time setup in `SKILL.md` › Launch, then `provar`. On Linux, `sudo apt-get install xvfb` and run under `xvfb-run -n <fixed number>`; a number already in use makes `xvfb-run` fail, so pick another (`ls /tmp/.X11-unix`). On Windows use PowerShell from the repo root, with `python` the 3.12 of the venv; keep `CB_VERIFICAR_RAIZ` short (`C:\cbv`) if paths get long.

With a key in `~/.cloakbrowser/license.key` (or `CLOAKBROWSER_LICENSE_KEY`), `--motor licenciado` also works there; see [`motores.md`](./motores.md) for what that adds and the rules.

The run never touches the machine's real Manager: own data folder, own port, own `HOME`. It can run while the real Manager is open.

## The owner's test Mac (agents on the VPS only)

`ssh fm-mac`, always under the Mac lock, in the background, with the log in `/tmp`, in a fresh folder with a space in its name, never in the real data folder or `/Applications`:

```bash
P=$(ssh fm-mac 'mktemp -d "/tmp/cbv mac.XXXXXX"')
git archive --prefix=repo/ HEAD | ssh fm-mac "tar -x -C '$P'"
ssh fm-mac "cat > '$P/rodar.sh' && chmod +x '$P/rodar.sh'" <<'EOF'
#!/bin/bash
set -u
cd "$1/repo" || exit 2
export PATH=/opt/homebrew/bin:$PATH CB_VERIFICAR_RAIZ="$1/corridas" PLAYWRIGHT_BROWSERS_PATH="$1/ms playwright" npm_config_cache="$1/npm-cache"
/opt/homebrew/bin/python3.12 -m venv "$1/venv" && . "$1/venv/bin/activate" || exit 3
python -m pip install -q -r backend/requirements.txt && python -m playwright install chromium >/dev/null || exit 4
(cd frontend && npm ci --no-audit --no-fund >/dev/null && npm run build >/dev/null) || exit 5
S=.agents/skills/verify-cloakbrowser-manager/scripts/verificar.py
python $S provar mac-teste; echo "exit teste=$?"
python $S provar mac-licenciado --motor licenciado abrir-app criar-perfil abrir-perfil; echo "exit licenciado=$?"
EOF
ssh fm-mac "nohup lockf -t 3600 /tmp/fm-mac.lock '$P/rodar.sh' '$P' > /tmp/cbv-mac-run.log 2>&1 < /dev/null &"
ssh fm-mac 'cat /tmp/cbv-mac-run.log'     # until it prints both exit lines
ssh fm-mac "cd '$P/corridas' && tar -c --exclude video */evidencias" | tar -x -C <local folder>
ssh fm-mac "rm -rf '$P'"
```

The licensed run uses the key already on that Mac (`~/.cloakbrowser/license.key`, read into the Manager's environment only) and the engine already in `~/.cloakbrowser`. Never run `cloakbrowser login`, never set `CLOAKBROWSER_BINARY_PATH` there, never use an engine from `cbbin-mac`/`cbbin-win`. Afterwards check that no file of the run contains the key: `ssh fm-mac "K=\$(cat ~/.cloakbrowser/license.key); grep -rlF \"\$K\" '$P/corridas' || echo nenhum"`.

## What differs per system

| | Linux | macOS | Windows |
|---|---|---|---|
| Host the Manager sees | `macos` (patched; Linux is Docker-only in production) | `macos` | `windows` |
| Profile window | on the xvfb display | on the desktop | on the desktop |
| Keychain | `chaveiro.json` | `chaveiro.json` (the real Keychain is never touched) | `chaveiro.json` |
| Process cleanup | process group + data folder in `ps` | process group + data folder in `ps` | `taskkill /T` + data folder in `Get-CimInstance` |
| Configurações title of the first section | `Este Mac` | `Este Mac` | `Este Mac` (the panel uses the same words on Windows) |
