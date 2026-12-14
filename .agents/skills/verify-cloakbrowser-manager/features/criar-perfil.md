# Creating a profile

A person presses **New Profile**, types a name in the form (`Profile Name`, placeholder `e.g. Amazon Seller #1`) and presses **Create**. The profile appears in the sidebar, the Todos filter count goes up by one, and the screen turns into **Edit Profile** for that profile. Each profile has its own row in the Manager's database and its own folder inside the data folder, where its browser keeps cookies and history.

## Sub-features

- `perfil-create` New Profile › name › Create; the sidebar row, `Todos <n>`, the Edit Profile heading; the row in `profiles.db` and the profile folder inside the data folder.
- `perfil-edit` **(no journey)** changing name or notes in Edit Profile and saving.
- `perfil-duplicate` **(no journey)** Duplicate options in the form.
- `perfil-archive` **(no journey)** archiving and unarchiving (`ArchivedProfile`).
- `perfil-tags-search` **(no journey)** tags, the tag filters next to Todos, `Search profiles…`, reordering by drag.

## How to get to it (user POV)

- Sidebar › **New Profile** (bottom). The form opens on the right with `Profile Name`, `Fingerprint Seed` (`Auto (random)`), Proxy, Timezone, Locale and more; only the name is needed.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green.

- **Create (`perfil-create`).** `verificar.py dirigir <run-id> criar-perfil`. Observable: `o formulário New Profile abre`, `o perfil aparece na barra`, `a tela passa a Edit Profile`, `o filtro Todos conta <n+1>`, `a API devolve o perfil novo`, `a linha está no banco da corrida`, `a pasta do perfil fica dentro da pasta de dados`. Evidence: `criar-perfil/01-formulario-preenchido.png`, `02-perfil-criado.png`; `efeitos.json` › `perfil` (id, name, folder). The name is `Verificação <run-id>`, which also checks accents end to end.
- **Edit, duplicate, archive, tags.** No journey yet: add one to `scripts/jornadas.py` (see `SKILL.md` › Drive) before claiming them.

## Gotchas

- The journey fills only the name. It never touches `Fingerprint Seed`, Proxy, Timezone, Locale or the launch arguments: those are out of this skill's scope (see `SKILL.md`).
- The profile folder is created on save, but the browser files inside it (`Local State`) appear only after the first Launch.
