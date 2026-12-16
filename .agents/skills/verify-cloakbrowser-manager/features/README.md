# CloakBrowser Manager verification map

The maintained source for verifying CloakBrowser Manager's user-facing behavior. Read this index, then the feature file, before driving. Procedure (launch, doctor, evidence, cleanup): [`../SKILL.md`](../SKILL.md). Which engine each step needs: [`../motores.md`](../motores.md).

## Baseline preconditions

- `scripts/verificar.py doctor` prints `doctor: vale dirigir` (machine), and `doctor <run-id>` does too after `subir`.
- Every run starts from an **empty** data folder (`<root>/<run-id>/dados do Manager`): no profiles, no `settings.json`, no license key, Compartilhamento off. A journey that needs a profile creates it through the panel first (`abrir-perfil` does, and says so in a line starting with `pré-condição`).
- The panel is the production build in `frontend/dist`, served by the backend on the run's port, opened in Playwright's headless Chromium at 1440×900.
- The profile's browser is the test engine unless the run was started with `--motor licenciado`.
- UI copy is mixed: the profile list, form and launch button are English (`New Profile`, `Launch`, `Opened in a native window`), Configurações and the quit screen are Portuguese. Copy exact strings from `frontend/src/`.

## Driving conventions

- Recipes below are literal: `verificar.py dirigir <run-id> <journey>` after `subir`, or `verificar.py provar <run-id> <journey>` for the whole cycle. Path: `.agents/skills/verify-cloakbrowser-manager/scripts/verificar.py`, from the repo root, under `xvfb-run -n <fixed number>` on Linux.
- Locate by role, label, title or visible text; the journeys in `scripts/jornadas.py` are the reference.
- One journey per evidence folder per run; a second `dirigir` of the same journey in the same run is refused. `sair` ends the Manager, so nothing can be driven after it in that run.

## Proof and skip reporting

- Proof = the PNG and accessibility tree of each step (`evidencias/<journey>/NN-*.png|.aria.yml`) + the effects outside the screen (`efeitos.json`, and the database, profile folder and `settings.json` checks in the `OK` lines) + `resultado.txt` ending in `RESULTADO: tudo certo`.
- Name the engine (`teste` or `licenciado`) and the system with every proof.
- A step that needs the licensed engine or two Macs is reported as not done, with the reason; never as verified through the test engine.

## Feature entry contract

Each feature file starts with an H1 and one paragraph of user-visible behavior, then exactly four H2s in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with verificar.py and Playwright`, `Gotchas`. Sub-features without a journey yet are marked **(no journey)**: they are on the map so a proof of them is known to be missing, not assumed.

## Features

- [Opening the Manager](./abrir-o-manager.md): the first screen from an empty data folder, the empty list and empty view, the license notice, the header buttons.
- [Creating a profile](./criar-perfil.md): New Profile, the form, the profile in the sidebar, the database row and the profile folder; edit, duplicate, archive, tags.
- [Opening and closing a profile](./abrir-perfil.md): Launch, Opened in a native window, the browser behind it (CDP, profile folder), Stop.
- [Configurações](./configuracoes.md): Este Mac (name, license key field, data folder), Compartilhamento (the screen only), Aquecimento (Chave da IA and the lists); Salvar, Cancelar, Fechar.
- [Quitting the Manager](./sair-do-manager.md): the power button in the header, the confirmation, `O CloakBrowser Manager parou`, the process gone.
- [Sharing profiles between two Macs](./compartilhamento-entre-macs.md): not drivable here; what to use instead.

## Other surfaces (not driven through the panel)

- [Portal web de sincronização](./portal-nuvem.md) · Jornada independente do Manager e do serviço de compartilhamento entre Macs.

- **The app shell** (`app_entry.py`, pywebview, port 8080, the `.dmg` in `packaging/`): see [`../limites.md`](../limites.md).
- **Backend rules** (`backend/tests`, `python -m pytest backend/tests -q`) and the panel's components (`cd frontend && npm test -- --run`): the CI's `backend` and `frontend` jobs. They prove rules, not a person's path.
- **The existing manual proofs** in `scripts/prova/` (`*_api.py` and `roteiros/*.md`): each one is tied to an issue. Use them for that issue; this map is for the general paths.
- **Not mapped yet**: the profile's Files tab, extensions, Aquecer and Aquecer vários (real sites, licensed engine), moving the data folder, versions of the Manager (`AtualizacaoAutomatica`, `VersoesAnteriores`), the login page of the Docker mode.
