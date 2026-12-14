# The helper scripts

Part of [`SKILL.md`](./SKILL.md). Read it before changing a script in `scripts/`, and when `limpar` exits 1.

## The scripts

| Script | Invocation | Does |
|---|---|---|
| `scripts/verificar.py` | `python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py <comando> …` | `doctor [<run-id>] [--motor …]` read-only check, exit 0/1; `subir <run-id> [--porta N] [--motor teste\|licenciado]` starts an isolated Manager and waits for `/api/status`; `dirigir <run-id> [journeys…]` runs the journeys; `limpar <run-id>` stops that run and removes its scratch, keeping `evidencias/`; `provar <run-id> [--porta N] [--motor …] [journeys…]` = subir + doctor + dirigir + limpar (always); `jornadas` lists the journeys; `servir --dados <folder>` is what `subir` runs in the background (never call it by hand; the folder only marks the run in the command line) |
| `scripts/test_limpar.py` | `python -I .agents/skills/verify-cloakbrowser-manager/scripts/test_limpar.py` | Tests that `limpar` never touches a reused PID or another run's `servir`, and still stops the run's own Manager. CI runs it on the three systems |
| `scripts/jornadas.py` | imported by `verificar.py dirigir` | The journeys (`PASSOS`): one function per journey taking `j` (`j.pagina` is the Playwright page, `j.corrida` the run, `j.ver`/`j.conferir` print `OK`/`FALHOU`, `j.fotografar` saves PNG + accessibility tree, `j.efeito` goes to `efeitos.json`) |

Both follow the repo's freios (`python scripts/freios/freios.py --commit`): no comments or docstrings, output through `sys.stdout.write` (or `print` only under `if __name__ == "__main__":`), files under the size limit.

## What `servir` changes in the app, and nothing more

- On Linux only: `backend.runtime.detect_host_os` returns `macos`, so the app runs in native mode (Linux normally means Docker + KasmVNC).
- `backend.chaveiro.ler_segredo` / `gravar_segredo` read and write `<run>/chaveiro.json` instead of calling `security` (the macOS Keychain). Every caller (the files password, the Chave da IA) goes through these two.
- `app.state.uvicorn_server` is set, as `app_entry.py` does, so `/api/shutdown` can stop the server.

Everything else is the production app from `backend.main`, served on `127.0.0.1` only.

## Cleanup's rules

- **Ours only.** `limpar` sends `/api/shutdown` only after `/api/settings` on the saved port reports the run's data folder; otherwise the port belongs to someone else and nothing is sent.
- **Only the run's own Manager.** The saved PID is shut down or killed only while its command line still shows `verificar.py servir --dados <the run's data folder>` (`subir` starts it that way). A PID that is alive with another command line was reused after the Manager exited: `limpar` says so and leaves it alone. If the command line cannot be read it does not kill and exits 1.
- **By PID and by folder, never by name.** After the shutdown it kills the confirmed Manager's process group (POSIX) or tree (`taskkill /T /F`, Windows), then any process whose command line contains the run's data folder (the profile browsers carry it in `--user-data-dir`). It never kills by name.
- **Evidence survives.** It deletes `dados do Manager`, `casa` and `chaveiro.json`, copies `manager.log` into `evidencias/` first, and prints the number of evidence files left.
- **Survivors fail loudly.** Exit 1 when the Manager or a process of the folder is still alive or the data folder could not be deleted. Re-running `limpar` on the same run ID is safe.

## Known gaps

- A run ID is checked only for its characters and for not existing yet; two `subir` with the same ID started at the same instant can both pass.
- `porta_livre` picks a free port and frees it before the Manager binds it; another program can take it in between (the Manager then fails to start and `subir` says so).
- On Windows the process tree is found with `taskkill /T` and `Get-CimInstance Win32_Process`; a browser that detached from the tree and has no data folder in its command line would not be found (not seen so far).
- `servir` imports the app in the same process as the patches; a module that copied `detect_host_os` or `ler_segredo` into its own namespace before the patch would not see it (none does today; `rg "from .runtime import detect_host_os|from .chaveiro import" backend` checks).
- The helpers have no tests of their own; they were proven by the runs listed in [`limites.md`](./limites.md), including a sabotaged Stop (the journey failed with 3 `FALHOU`, as it should).
