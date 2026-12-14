---
name: verify-cloakbrowser-manager
description: "Drive and prove CloakBrowser Manager (FastAPI backend + React panel in frontend/, opening CloakBrowser profiles in native windows) the way a user does: open the app from an empty data folder, create and open profiles, visit the Configurações sections, quit. Primary surface: the panel at http://127.0.0.1:<port>/ driven by Playwright (Python) through scripts/verificar.py, with a real browser process per profile. Use when you must show that a change to the panel, the profile list, opening/closing profiles, Configurações or quitting actually works, capture screenshots, accessibility trees, video and on-disk effects as evidence, or check that a feature still behaves after a change. Runs on Linux (xvfb), macOS and Windows, on GitHub runners or on a contributor's machine."
---

# Verify CloakBrowser Manager

Read cold, mid-task. Everything here was run on this repo; if a command disagrees with reality, the repo wins: fix this file in the same PR.

**Never touch fingerprint, anti-detection, user agent, timezone or launch language (`--accept-lang` / Accept-Language).** This skill only observes: it opens profiles with their defaults and never edits those settings, never records the user agent, and the fingerprint topic (#136, #134, #83) is out of its scope.

## What there is to drive

| Surface | What the user touches | How you drive it | Covered here |
|---|---|---|---|
| **The panel** (`frontend/src/`, served by `backend/main.py` from `frontend/dist`) | The profile sidebar (`Profile sidebar`), New Profile, Launch/Stop, Configurações (Este Mac, Compartilhamento, Aquecimento), Sair do Manager | `scripts/verificar.py` starts a Manager on its own port and data folder and runs the journeys in `scripts/jornadas.py` with Playwright's Chromium, headless | **Primary.** Launch/Doctor/Drive/Evidence/Cleanup below |
| **The profile browser** | The CloakBrowser window a profile opens in | Observed, not clicked: the Manager's CDP proxy (`/api/profiles/<id>/cdp/json/version`), the profile folder, `/api/profiles/<id>/status` | Inside `abrir-perfil` |
| **The app shell** (`app_entry.py`, `run.py`, `run-macos.sh`, `run-windows.bat`, `packaging/`) | The pywebview window (WKWebView on Mac, WebView2 on Windows) on port 8080 | Not driven: the helper serves the same app in-process on a free port, like `app_entry.py` does, and a Chromium tab stands in for the window | [`limites.md`](./limites.md) |
| **REST API** (`/api/*`) | Nothing directly; the panel calls it | `curl`/`urllib` against the run's port, for effects only | Used as evidence, never as the user path |
| **Two Macs sharing profiles** (`backend/emprestimo.py`, server, Tailscale) | Configurações › Compartilhamento, Em uso, sending on close | Not drivable on one machine | [`features/compartilhamento-entre-macs.md`](./features/compartilhamento-entre-macs.md), `docs/teste-de-aceitacao-dois-macs.md` |

Two engines can open a profile. Which one a step needs is in [`motores.md`](./motores.md):

- **Test engine** (`--motor teste`, the default): Playwright's stock Chromium given to the Manager through `CLOAKBROWSER_BINARY_PATH`, no license key. It runs anywhere, including GitHub runners. It proves the Manager's own behavior (panel, database, profile folder, process lifecycle, CDP proxy), **not** the CloakBrowser engine.
- **Licensed engine** (`--motor licenciado`): the official CloakBrowser build the Manager downloads with a license key. It runs only on a machine that has a key. Never on a GitHub runner (no secret there).

## Launch

One-time setup per checkout (skip if the Doctor is green). Python 3.12 and Node 24, as in `.github/workflows/ci.yml`:

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt             # brings playwright and cloakbrowser
python -m playwright install chromium               # Linux runners: python -m playwright install --with-deps chromium
(cd frontend && npm ci && npm run build)            # the panel is served from frontend/dist
```

`npm run build` also rewrites the tracked `frontend/tsconfig.tsbuildinfo`; `git checkout frontend/tsconfig.tsbuildinfo` before committing.

Every command below runs from the repository root with that Python. The whole proof in one command (start, doctor, drive, cleanup, evidence kept):

```bash
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py provar <run-id> [journeys…]
# Linux: the profile opens a real window, so give it a display with a FIXED number (never -a):
xvfb-run -n 571 -s "-screen 0 1440x900x24" python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py provar <run-id>
```

Step by step, for exploring:

```bash
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py subir <run-id> [--porta N] [--motor teste|licenciado]
```

`subir` starts `verificar.py servir` in the background: the app from `backend.main` under uvicorn on `127.0.0.1:<port>` (a free port unless `--porta`), with `CLOAKBROWSER_MANAGER_DATA_DIR` = `<run>/dados do Manager` (a fresh, empty folder with a space in its name), every other `CLOAKBROWSER_*` variable, every `CB_FAKE*` variable and `AUTH_TOKEN` removed, `HOME`/`USERPROFILE` = `<run>/casa`, and the restic/AI secrets of `backend/chaveiro.py` kept in `<run>/chaveiro.json` instead of the macOS Keychain. On Linux it also reports the host as `macos`, because the Manager only runs natively on Mac and Windows (Linux is Docker + KasmVNC, see [`limites.md`](./limites.md)). Ready = it prints `pronto: http://127.0.0.1:<port> …`, which it does only after `/api/status` answers, i.e. after the app's startup (database creation, repairs, engine check) finished. On Linux, step-by-step needs a display that outlives the command: `Xvfb :573 -screen 0 1440x900x24 & echo $! > /tmp/cb-xvfb-573.pid; export DISPLAY=:573`, and `kill "$(cat /tmp/cb-xvfb-573.pid)"` at the end.

Runs are isolated: each run ID has its own folder under `CB_VERIFICAR_RAIZ` (default `<system temp>/cb-verificar`), its own port and its own data folder, so several runs can go side by side and none touches the user's real Manager (`~/Library/Application Support/CloakBrowser Manager`, `%APPDATA%`, port 8080). The test engine shares one cache, `<root>/cache do motor de teste`, so the GeoIP database (~70 MB, downloaded by the `cloakbrowser` package on the first launch) comes down once per machine.

**A run ID is single-use.** `subir` refuses a run ID whose folder exists (exit 1), so earlier evidence is never overwritten. Give each run its own ID (`pr170-linux`, then `pr170-linux-2`), including after a failure.

## Doctor

```bash
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py doctor [<run-id>] [--motor teste|licenciado]
```

Read-only. Without a run ID it checks the machine: repo and commit (and whether there are uncommitted changes), Python 3.12, the `cloakbrowser` version pinned in `backend/requirements.txt`, Playwright's Chromium, `frontend/dist/index.html` (and warns when it is older than `frontend/src`), `DISPLAY` on Linux, and with `--motor licenciado` that a key exists (never shown). With a run ID it also checks the instance: the process is alive, `/api/status` answers (host, runtime, viewer, license tier, engine version, counts), and **the port is ours**: `/api/settings` reports the run's data folder. Exit 0 prints `doctor: vale dirigir`; exit 1 names the fix on each `FALHOU` line. Run it first whenever anything looks off.

## Drive

```bash
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py dirigir <run-id> [journeys…]
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py jornadas      # lists them
```

The journeys, in the default order: `abrir-app`, `criar-perfil`, `abrir-perfil`, `configuracoes`, `sair` (`sair` quits the Manager, so it goes last). Each opens a new headless Chromium page on the run's panel, clicks as a user would, and prints one line per check, `OK` or `FALHOU` (with what it saw), then `RESULTADO: tudo certo` or `RESULTADO: FALHOU (n)`. Exit 0 only when nothing failed. A journey refuses to run (exit 2) if its evidence folder in that run already has files.

Which journey proves which feature, and what it checks, is in `features/<feature>.md`; the index is [`features/README.md`](./features/README.md). **Read the matching feature file before driving.** Rules of the road:

- **Existing behavior:** run the mapped journeys as written. They assert what a person sees and what ends up in the database, the profile folder, `settings.json` and the process table.
- **New or changed behavior:** add the journey to `scripts/jornadas.py` (a function taking `j`, registered in `PASSOS`) and its line to `JORNADAS` in `verificar.py`, then the feature file. Locate by role, label, title or visible text taken from `frontend/src/` (`get_by_role("button", name="Launch")`, `get_by_title("Configurações")`, `get_by_label("Nome deste Mac")`), never by position. Copy is mixed English/Portuguese in the code: read the exact string there, never translate it.
- **Throwaway exploration:** `subir`, then drive by hand with Playwright against the printed URL, then `limpar`. Do not leave scratch journeys in `jornadas.py`.
- **Never** type a license key into the panel, turn on Compartilhamento, start Aquecimento or a batch, or change a profile's fingerprint, proxy, timezone, locale or launch arguments in a journey. Those either need the licensed engine and the network, or are out of this skill's scope.

Env knobs: `CB_VERIFICAR_RAIZ` (where runs live; keep it short on Windows), `CLOAKBROWSER_LICENSE_KEY` (only read with `--motor licenciado`; otherwise `~/.cloakbrowser/license.key`).

## Evidence

Everything goes to `<root>/<run-id>/evidencias/`:

| File | What it is |
|---|---|
| `resultado.txt` | Every `OK`/`FALHOU` line and the `RESULTADO:` line, appended per `dirigir` |
| `<journey>/NN-<step>.png` | The screen the person saw at that step (full page) |
| `<journey>/NN-<step>.aria.yml` | The page's accessibility tree at the same moment |
| `<journey>/video/*.webm` | The journey recorded from start to end |
| `<journey>/efeitos.json` | Effects read outside the screen: status, profile id and folder, engine version, Mac name, the quit question |
| `manager.log` | The Manager's log for the run (copied by `limpar`) |

Proof standards:

1. **Exercise the real user path.** Click New Profile, type the name, press Create; press Launch, then Stop; open Configurações. The API is read for effects only; never create, launch or save through it to make a journey pass.
2. **Capture the action and the resulting state**, not just the last screen: the PNG and accessibility tree of each step plus the value behind it (`efeitos.json`).
3. **Verify side effects next to what is visible**: the row in `profiles.db`, the profile folder inside the run's data folder, `Local State` written by the browser, `settings.json`, the CDP answer, the process gone after quit.
4. **Mocks only at production boundaries.** The helper replaces three things, and nothing else: the engine binary (test engine), the macOS Keychain (`chaveiro.json`), and on Linux the host OS. It also points `HOME` at an empty folder, which is isolation, not a mock. Say so in the proof.
5. **A run that passes is not enough**: open the PNGs and read them.
6. **Report what you did not prove** ([`limites.md`](./limites.md)): the engine itself when you used the test engine, two Macs, the pywebview window, Windows if you did not run there. Do not report a feature as verified through a different entry point.

For the PR body, quote the command, the system, the engine (`teste` or `licenciado`), the `RESULTADO:` line and the evidence path.

## Cleanup

```bash
python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py limpar <run-id>
```

Stops only what that run started: asks its own Manager to quit through `/api/shutdown` (after checking the port reports the run's data folder), waits up to 30 s, then kills the saved PID's process group (`taskkill /T` on Windows), and kills any process whose command line contains the run's data folder (a profile browser left behind). It removes `dados do Manager`, `casa` and `chaveiro.json`, copies `manager.log` into `evidencias/`, **keeps `evidencias/`** and prints how many files remain. Exit 1 if anything is still alive or the data folder still exists. `provar` always runs it, also after a failure. Run it yourself after a failed or interrupted `subir`/`dirigir`.

Never kill by process name (`pkill chrome`, `killall Python`): that takes the user's real Manager or another run.

To throw away the evidence too: `rm -rf "<root>/<run-id>"`.

## Branches

- **Which engine a step needs, and the rules for the licensed one**: [`motores.md`](./motores.md).
- **Running on a GitHub runner, on a contributor's machine, on Windows, or on the owner's test Mac**: [`plataformas.md`](./plataformas.md).
- **A PR that changes a user-facing feature**: [`mapa-de-features.md`](./mapa-de-features.md) (update `features/` or say "feature map unchanged").
- **Changing `scripts/verificar.py` or `scripts/jornadas.py`, or a cleanup that exited 1**: [`ajudantes.md`](./ajudantes.md).
- **Writing what a proof does not cover**: [`limites.md`](./limites.md).
