# Which engine opens the profile

Part of [`SKILL.md`](./SKILL.md). Read it before choosing `--motor`, and before writing which engine a proof used.

## Test engine (`--motor teste`, default)

- `verificar.py` asks Playwright for its Chromium (`python -m playwright install chromium`) and gives that path to the Manager as `CLOAKBROWSER_BINARY_PATH`. No license key is set, and `CLOAKBROWSER_CACHE_DIR` points to `<root>/cache do motor de teste`, so the `cloakbrowser` package never sees `~/.cloakbrowser/license.key`.
- The Manager goes through its real launch path: `browser_manager.launch_persistent_context_async`, the profile folder, the CDP port, the status, stop. The browser is stock Chromium: it ignores the CloakBrowser-only switches the Manager passes.
- The panel shows `No key` in the header and `No license key set` on the empty screen, because the license tier is `none`. That is the expected screen for this engine, and `abrir-app` checks it.
- Runs on Linux (with a display), macOS and Windows, on GitHub runners and anywhere else.

What it proves: the Manager's behavior around a browser. What it does **not** prove: anything about the CloakBrowser build itself (version, downloads, license tiers and seats, what a site sees).

## Licensed engine (`--motor licenciado`)

- The key comes from `CLOAKBROWSER_LICENSE_KEY` or, if unset, from `~/.cloakbrowser/license.key`, and is passed only in the Manager process's environment. It is never printed, logged by the helper, written to a file or put in a PR.
- `CLOAKBROWSER_BINARY_PATH` is removed and `CLOAKBROWSER_CACHE_DIR` is set to the real `~/.cloakbrowser` of the person running it (the run's own `HOME` is a scratch folder, so the default would miss it). The Manager uses the official build already there, and downloads it there if missing.
- The data folder is still the run's own; the user's real profiles are never opened.
- Never on a GitHub runner: the repository has no secret, and must not get one for this.

Rules (the same as in `scripts/prova/roteiros/`): never run `cloakbrowser login`; never point `CLOAKBROWSER_BINARY_PATH` at an engine from `cbbin-win` or `cbbin-mac` (forbidden); do not change the engine version or let it update. Without a key, stop and write "licensed engine step not done" in the proof.

## What needs which

| Step | Test engine | Licensed engine | Two Macs + server |
|---|---|---|---|
| Open the app, create, open, stop a profile, Configurações, quit (`abrir-app`, `criar-perfil`, `abrir-perfil`, `configuracoes`, `sair`) | yes | yes | no |
| The engine version shown in the header, seats, the `Launching…` stages that download the engine, license errors with a real key | no | yes | no |
| Aquecer / Aquecer vários (real searches and sites) | no (no journey) | by hand, as in `scripts/prova/roteiros/102.md` | no |
| Sharing a profile between two Macs: Em uso, sending on close, downloading on open | no | no | yes: `docs/teste-de-aceitacao-dois-macs.md` |
