# Quitting the Manager

The power button in the header (`Sair do Manager (para o servidor)`) asks for confirmation, then stops the Manager: open profiles are closed, pending sends finish, the server process ends, and the page shows **O CloakBrowser Manager parou**. In the app this also closes the window.

## Sub-features

- `sair-confirm` the browser's confirmation question before quitting.
- `sair-stopped` the screen `O CloakBrowser Manager parou`, the Manager's process gone, the port silent.
- `sair-with-profile-open` **(no journey)** quitting with a profile open closes its browser first.
- `sair-with-sends` **(no journey; two Macs)** quitting while profiles are still being sent to the server waits for them.

## How to get to it (user POV)

- Header › power button (right of the gear) › confirm.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green. It ends the run's Manager: drive it last.

- **Quit (`sair-confirm`, `sair-stopped`).** `verificar.py dirigir <run-id> sair`. Observable: `a tela diz O CloakBrowser Manager parou`, `o Manager perguntou antes de sair` (the journey accepts the dialog), `o processo do Manager terminou`, `a porta não responde mais`. Evidence: `sair/01-manager-parou.png`; `efeitos.json` › `pergunta` (the question's text). `limpar` afterwards finds nothing alive and only removes the folders.

## Gotchas

- The helper serves the app the way `app_entry.py` does (uvicorn with `app.state.uvicorn_server`), so `/api/shutdown` ends the process as in the app; the pywebview window itself is not part of this run ([`../limites.md`](../limites.md)).
