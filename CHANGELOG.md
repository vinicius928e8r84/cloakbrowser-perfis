# Changelog

All notable changes to CloakBrowser Manager are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **The Manager updates itself on the Macs that share profiles (behind the sharing option, on by default once sharing is on).** On start and every ten minutes the Manager looks for the newest of the agreed Manager version and the latest GitHub Release, downloads the `.dmg`, checks it against the published SHA-256 (the `SHA256SUMS` asset and the API digest must agree), checks the app inside (bundle id, version, `codesign --verify`, which only proves the ad-hoc signed bundle was not altered) and swaps it in only when no profile is open, none is being uploaded and no batch runs; it warns for a few seconds, then reopens and, if the new app does not answer, puts the old one back. It never goes to an older version, never touches a copy that is not the installed app, and refuses to open new profiles while it swaps. A Mac that updates first rewrites the agreed Manager version (only forward, and only when its browser is exactly the agreed one: the agreed browser is never raised automatically). The browser follows only the agreed version: a Mac that is behind downloads it by the official path (SHA-256 and signature checked by the Pro key) without closing open profiles. A new warning appears when the agreed browser has been 30 days behind the newest Pro browser (counted from when this Manager first saw the newer one), with "Combinar esta versão". "Atualizar este Mac sozinho" turns it off in Settings › Sharing. The sharing refusal now says it is updating instead of sending you to download by hand.

- **Extensions in several profiles go through the lock (behind the sharing option).** "Adicionar", "Usar também em…" and "Atualizar…" now ask which profiles first. Each free profile takes the lock, writes, sends and lets go; a profile held by the other Mac is skipped and not changed ("Com Mac do escritório desde 14:32. Não mudou."). The result lists every profile, a strip reminds how many were left without the change, and "Tentar de novo nos que faltaram" redoes only those. A profile held by the other Mac shows its extensions read-only. The extensions folder of the profile (`profile-home/<id>/extensions`, nothing else) now travels with the lent version, so the extension reaches the other Mac; an older version without that part is still read, and downloading it never deletes the local folder. With the option off nothing changes.

- **Profiles the Mac already has go up in the background (behind the sharing option).** Once the entry assistant is done, the existing profiles are sent to the server one at a time while the Mac stays usable; the top shows "Enviando perfis: 3 de 12" and each profile not yet sent says "Aguardando envio" and does not appear on the other Mac. Opening or editing one sends it first. Closing the Manager midway resumes at the next start (and every few minutes). A name already in use goes up with "Nome repetido, renomeie um"; a profile whose code is already on the server goes up as a separate version. Extensions kept by a path on this Mac are copied inside the profile, with a notice for the ones that start from zero (no key of their own) and for folders that no longer exist; the original stays.

- **Forçar liberação e versão separada (shared profiles, behind the same per-Mac option).** A profile held by another Mac shows "Em uso" with a menu and "Forçar liberação", after a confirmation that says who has it and since when; the old lock is kept on the server, nothing is deleted. The Mac that lost the lock keeps its browser open with a notice, and on close its work is sent as a **separate version** without touching the lock. The profile then offers "Usar esta versão" (closed and free only; the previous version stays) or "Deixar como está". Off by default: with the option off nothing changes.

- **Settings › Sharing (Compartilhamento): server address, files account and "Testar conexão".** The check reads the local Tailscale state (is this Mac on the private network, does the server answer SSH), writes the Manager's own `known_hosts` from it and opens a test SFTP session. Behind it sits the first piece of the shared-profile work: a per-profile lock and restic versions, over SFTP in production and over a local folder in tests. restic is pinned to an exact version and shipped inside the Mac app. Nothing opens or changes profiles yet.

- **Agreed version of the Manager and the browser, kept on the server (Settings › Sharing).** A new per-Mac option, "Usar o compartilhamento neste Mac", comes **off**: while it is off the Manager behaves exactly as before and never talks to the server. When it is on, `comum/versao-combinada.json` on the server records the Manager and browser versions both Macs use. Opening a profile checks it and, if a piece differs, refuses with a message in Portuguese saying which one, plus "Baixar a versão combinada" (the browser, through the official path and only with the Pro key, never copied from the other Mac) or "Baixar o Manager combinado" (opens that version's page on GitHub). "Combinar esta versão" writes this Mac's versions; going back to an older one asks for confirmation and warns that profiles opened on the newer version may not open on the older one. Settings also tells you about a new browser and a new Manager from this repo, and downloads nothing by itself. Without a Pro key the Manager says the exact version depends on it and keeps working.

- **Entry assistant for the sharing (Settings › Sharing).** Turning "Usar o compartilhamento neste Mac" on opens, the first time, a seven-step assistant in Portuguese: Mac name, data folder (FileVault line and backup-encryption sentence), server ("Testar conexão"), versions, restic password, profiles and "Pronto". The Manager looks at the server itself. With no password and no profiles this is the first Mac: it creates the restic password, keeps it on the server and in this Mac's Keychain (its own item, never "Safe Storage") and offers "Imprimir a folha" (restic password, server address and files account, never the private-network password) or skipping. On the other Mac it reads the password from the server into the Keychain, with nothing to type. A server that has profiles but no password is never given a new one. "Agora não" leaves the banner "Este Mac ainda não entrou no compartilhamento. Continuar a entrada". With the option off (the default) there is no assistant, banner or server call, and opening profiles is untouched. Uploading profiles comes later.

- **Lending a profile between the Macs, behind the sharing option.**

- **Shared profile catalog, behind the sharing option.** Creating a profile sends it to the server; the list checks locks and new profiles on open and every 30 s, shows a padlock ("Com Mac do escritório desde 14:32 (há 2 h)"), a "Novo · criado em …" badge and "Nome repetido, renomeie um". Editing, archiving, resetting and duplicating take the lock first and are refused while the other Mac holds it. Nothing is deleted.

- **A failed upload keeps the lock and is retried; closing the Manager sends first (behind the sharing option).** A profile that could not be uploaded shows "Não enviado — tentando de novo" with an "Enviar agora" button, the Manager retries by itself every three minutes, and this Mac can reopen the profile meanwhile (without the server). Quitting with profiles open closes them, shows "Enviando N perfis…" and exits only after the upload. At start, profiles still waiting for upload are sent before auto-launch, and an auto-launch profile held by the other Mac is skipped with a notice. With the option off nothing changes.


### Changed
- **Releases now build only the macOS `.dmg`.** The Windows installer and the Docker image are gone from the release recipe. Numbering is this repo's own, from 1.0.0 (test tags look like `v1.0.0-teste.1` and publish as pre-releases). The release notes are in Portuguese and explain "Open Anyway" (Privacy & Security). Settings → Este Mac shows the Manager version.
- **"Excluir" is gone; "Arquivar" takes its place.** `DELETE /api/profiles/{id}` no longer exists. `POST /api/profiles/{id}/archive` hides a profile (it does not open, change, reset or duplicate, and automatic launch skips it) and `POST /api/profiles/{id}/unarchive` brings it back to the same place in the list. The folder, database row, tags and attached files are never touched. The list gets an "Arquivados (N)" filter, a warning when a search also matches an archived name, and a read-only view with "Desarquivar".
- **Profile names are unique, archived ones included.** Creating or renaming to a name already in use is refused with 409 and a message in Portuguese, plus a "Desarquivar" shortcut when an archived profile holds the name. Profiles that already share a name keep opening. Duplicating twice now gives "(copy)" and "(copy 2)".
- **Database migration:** `profiles` gains a nullable `archived_at` column. The column is added in place; no row is moved, copied or removed.
- **The browser no longer updates itself.** The Manager turns the CloakBrowser auto-update off, asks for the fixed password/cookie key (`--use-mock-keychain`) itself, and always uses the Stable channel. The "new Manager version" banner (which looked at the original CloakHQ Manager) and the Preview channel option are gone.
- **The data folder must be outside the cloud, and can be moved.** At start the Manager checks whether the data folder is in iCloud Drive (including synced Desktop and Documents, read from the macOS synced-file attribute), a cloud-app folder, an old Dropbox folder or a network folder. If it is, the list still shows but opening a profile is refused, with a screen in Portuguese and a "Mover a pasta de dados" button. `GET /api/data-folder` reports the state and `POST /api/data-folder/move` copies everything (database copied as a file, profile paths rewritten only in the copy) to the default folder or to a folder typed in Settings → Este Mac, checks that nothing is missing and leaves the old folder untouched. The new folder is remembered in `pasta-de-dados.json` inside the default folder and is used after a restart; `CLOAKBROWSER_MANAGER_DATA_DIR` still wins when set. Nothing is deleted. The `logs` folder is not copied.
- **Backend dependencies are pinned to the exact versions in use** instead of "this version or newer".

## [0.2.2] - 2026-11-20

### Changed
- **Default search engine is now a per-profile dropdown: Google, Bing, DuckDuckGo or None.** It replaces the "Set Google as the default search engine" checkbox. The browser now ships with Google as its default, so the Manager no longer runs a one-time setup launch to add it. Existing profiles are set to Google. An engine picked in the browser's own settings still takes priority over the dropdown.
- **Upgrades the CloakBrowser engine dependency to 0.7.3 or newer.** It supports Playwright 1.65 and keeps Playwright at the tested version, so a newer Playwright release can no longer break the install.
- **Updated frontend, Python, and CI dependencies.**

### Fixed
- **No more "Default-search-engine setup failed … Add dialog stayed disabled after fill" warning on launch.** The setup step that logged it has been removed.
- **The live view no longer disconnects at random.** Sessions dropped with "Unsupported encoding" or "Unexpected server message (type 180)", most often on large screen updates or when copying text in the remote browser. Copied CJK text no longer turns into `?`. Thanks to [qjebbs](https://github.com/qjebbs) (#61).

## [0.2.1] - 2026-11-08

### Added
- **Profile tag filters with counts.** Show all profiles, only untagged profiles, or profiles matching every selected tag. Search now includes profile names, proxies, and notes, and the list shows tags and notes together. Drag-and-drop reordering stays available when no filters are active. Thanks to [shellus](https://github.com/shellus) (#46).
- **Configurable sidebar width.** Set `SIDEBAR_WIDTH` without rebuilding the frontend. Supports `px`, `rem`, `em`, and `vw`, with a `16rem` fallback for invalid values. Thanks to [shellus](https://github.com/shellus) (#46).

### Changed
- **Upgrades the CloakBrowser engine dependency to 0.7.1 or newer.**
- **Updated Python, frontend, and build/CI dependencies.** Running from source now requires Node.js 24.15+. Native setup installs shared build tooling before application dependencies, while retaining Python 3.10 support.

## [0.2.0] - 2026-11-01

### Changed
- **Bundles the CloakBrowser 0.7.0 engine: a license key is now required to launch profiles.** A free key takes one email and runs the latest build. Without a key, the Manager opens on a "No license key set" screen with links to enter a key in Settings or get a free one, the top bar shows "No key", and launching a profile shows the free-key link. Saving a key in Settings takes effect right away, no restart needed.
- **The Docker image no longer contains a browser build.** The latest build downloads on the first start with a key.

## Older versions

Notes for versions 0.1.0 to 0.1.8 are in [docs/changelog/CHANGELOG-0.1.x.md](docs/changelog/CHANGELOG-0.1.x.md).
