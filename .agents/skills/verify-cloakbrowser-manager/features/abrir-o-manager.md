# Opening the Manager

A person opens CloakBrowser Manager and sees, on the left, the profile sidebar with a search field, the Todos filter and the **New Profile** button at the bottom, and on the right the empty view. With no license key the empty view says `No license key set` and points to Settings; with a key it says `Select a profile or create a new one`. The header carries the license badge (`No key` without one), the Configurações gear and the power button that quits.

## Sub-features

- In **Perfis**, click one or more tags in the filter strip. Each selected tag stays raised in place. The list includes every profile with at least one selected tag, once. Click a tag again to deselect it. Clearing the last tag restores all profiles matching the other filters.

- On the web and in the desktop app, **Atualizar página** sits to the right of **Sistema online**. It turns once, then reloads the current page. With reduced motion enabled, it reloads immediately.

- `abrir-first-screen` the sidebar (`Profile sidebar`), `No profiles yet` with an empty data folder, **New Profile**, the header buttons titled `Configurações` and `Sair do Manager (para o servidor)`.
- `abrir-no-key` the empty view without a key: `No license key set`, `Enter a key in Settings…`; the header badge `No key`.
- `abrir-with-key` the empty view with a key: `Select a profile or create a new one` (licensed engine only).
- `abrir-fresh-data` from an empty data folder the Manager creates `profiles.db` in it and reports `runtime_mode: native`, `viewer_mode: native-window`.

## How to get to it (user POV)

- Open the Manager (the app on Mac/Windows, or `python run.py` and `http://127.0.0.1:8080`). The panel is the first and only screen.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green after `subir`; data folder empty.

- **First screen, no key (`abrir-first-screen`, `abrir-no-key`, `abrir-fresh-data`).** `verificar.py dirigir <run-id> abrir-app`. Observable: `OK` for the sidebar, New Profile, Configurações, the quit button, `No profiles yet`, `a vista vazia diz 'No license key set' (licença: none)`, the run's data folder from `/api/settings`, `profiles.db` in it, native mode. Evidence: `abrir-app/01-tela-inicial.png`; `efeitos.json` › `status`.
- **With a key (`abrir-with-key`).** Same command on a run started with `subir <run-id> --motor licenciado`. The journey picks the text by the license tier in `/api/status`, so the line becomes `a vista vazia diz 'Select a profile or create a new one' (licença: pro)`; `efeitos.json` › `status.binary_version` names the engine.

## Gotchas

- The test engine has no key on purpose, so `No key` and `No license key set` are what it must show; they are not a failure.
- On Linux the helper reports the host as `macos` (the Manager has no native Linux mode, only Docker): the screen is the Mac one.
- The first `GET /api/status` after start can take seconds while the Manager checks the engine; `subir` only says `pronto` after it answers.
