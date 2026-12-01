# Changelog

All notable changes to CloakBrowser Manager are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Settings › Sharing (Compartilhamento): server address, files account and "Testar conexão".** The check reads the local Tailscale state (is this Mac on the private network, does the server answer SSH), writes the Manager's own `known_hosts` from it and opens a test SFTP session. Behind it sits the first piece of the shared-profile work: a per-profile lock and restic versions, over SFTP in production and over a local folder in tests. restic is pinned to an exact version and shipped inside the Mac app. Nothing opens or changes profiles yet.

- **Agreed version of the Manager and the browser, kept on the server (Settings › Sharing).** A new per-Mac option, "Usar o compartilhamento neste Mac", comes **off**: while it is off the Manager behaves exactly as before and never talks to the server. When it is on, `comum/versao-combinada.json` on the server records the Manager and browser versions both Macs use. Opening a profile checks it and, if a piece differs, refuses with a message in Portuguese saying which one, plus "Baixar a versão combinada" (the browser, through the official path and only with the Pro key, never copied from the other Mac) or "Baixar o Manager combinado" (opens that version's page on GitHub). "Combinar esta versão" writes this Mac's versions; going back to an older one asks for confirmation and warns that profiles opened on the newer version may not open on the older one. Settings also tells you about a new browser and a new Manager from this repo, and downloads nothing by itself. Without a Pro key the Manager says the exact version depends on it and keeps working.

- **Entry assistant for the sharing (Settings › Sharing).** Turning "Usar o compartilhamento neste Mac" on opens, the first time, a seven-step assistant in Portuguese: Mac name, data folder (FileVault line and backup-encryption sentence), server ("Testar conexão"), versions, restic password, profiles and "Pronto". The Manager looks at the server itself. With no password and no profiles this is the first Mac: it creates the restic password, keeps it on the server and in this Mac's Keychain (its own item, never "Safe Storage") and offers "Imprimir a folha" (restic password, server address and files account, never the private-network password) or skipping. On the other Mac it reads the password from the server into the Keychain, with nothing to type. A server that has profiles but no password is never given a new one. "Agora não" leaves the banner "Este Mac ainda não entrou no compartilhamento. Continuar a entrada". With the option off (the default) there is no assistant, banner or server call, and opening profiles is untouched. Uploading profiles comes later.

- **Lending a profile between the two Macs (happy path).** With "Usar o compartilhamento neste Mac" on, opening a profile takes its lock on the server, downloads only what changed (or opens straight away when the newest version is already this Mac's) and then launches; the button says "Pegando a trava…", "Baixando (12 de 30 MB)…" and "Abrindo…", and "Cancelar" during the download gives the lock back. Closing the profile (Stop, closing the window or a crash) sends it and only then releases the lock. The version holds the browser folder without locks, caches or the preview, the profile row without its absolute path, attachments and downloads. With the server out of reach the profile does not open and nothing is done. If sending fails at close the lock stays with this Mac and the same Mac reopens the profile as it was. Nothing is ever deleted: no profile, database row, folder or version (only files of the same profile folder that the newer version no longer has are replaced). With the option off (the default) opening is untouched.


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

## [0.1.8] - 2026-10-14

### Added
- **Transparent proxy and portable cookies, per profile.** Two new checkboxes under Compatibility, both off by default. **Transparent proxy connection** turns on the browser's stronger proxy connection mode. It needs one `http://` proxy with a username and password, so any other proxy is refused at launch with a clear message (HTTP 400) instead of starting a browser with no network. **Portable cookies** lets a profile move to another machine with its logins. Only cookies saved while it is on are portable, so turn it on before logging in. Existing profiles get both settings switched off, and duplicating a profile copies them.

### Changed
- **Bundles the CloakBrowser 0.6.3 engine.** Humanized typing, mouse moves and scrolling follow measured human timing, humanized clicks reach popups inside scrolling panels, and humanized actions work on Playwright 1.64. A proxy exit in a country with no mapped language no longer fails the launch.

## [0.1.7] - 2026-10-11

### Fixed
- **Profiles stayed stopped after booting without internet.** On a host with no internet uplink (e.g. after a power cut), the display server exited at startup, so auto-launched profiles never came up. It now starts offline too.

### Changed
- **Bundles the CloakBrowser 0.6.1 engine.** Profiles with humanize on now humanize the page they open with; on 0.6.0 that first page could run without it.

## [0.1.6] - 2026-10-08

### Added
- **Duplicate a profile together with its browser state.** `POST /api/profiles/{id}/duplicate` now accepts `{"include_browser_state": true}`, which copies the source profile's cookies, logged-in sessions, history and local storage into the clone alongside its settings and fingerprint — so the copy launches as the same identity *and* the same session. The source is held stopped for the whole copy — a launch, reset or delete of it is refused with 409 until the copy finishes, and a source that is still launching or closing is refused too — and the clone only appears in the list once its directory is complete, so a half-built clone can never be launched or deleted. Chromium's single-instance lock files and the source's preview frame are left behind; a failed copy leaves nothing behind. Reset and Delete now also refuse (409) a profile whose browser is still launching or closing, instead of touching a directory Chrome is using, and Launch refuses (409) a profile whose previous browser is still closing instead of starting a second Chrome on the same directory. In the profile editor, **Duplicate** becomes a split button: the button itself still makes a config-only copy, and its menu offers **With browser state** (disabled until the profile is stopped). Without the flag the endpoint behaves exactly as before.
- **Send files to a profile, and keep what it downloads.** A profile now has files of its own: `POST /api/profiles/{id}/files` uploads one, `GET` lists them or fetches the bytes, `DELETE` removes one. Under Docker the browser cannot see your filesystem, so an upload also appears in the guest's own file dialog under **Uploads — <profile>**, letting a website's "Choose file" button reach it, and files the browser downloads are captured automatically instead of being trapped in the container — published only once the transfer completes, so a half-written download is never served. The live viewer gains a files button: upload, drop a file onto the screen, fetch one back, or remove one. Files are stored beside the profile rather than inside it, so duplicating a profile's browser state never copies its documents, and deleting a profile deletes them with it. Per-profile limits are configurable (`ARTIFACT_MAX_BYTES`, `ARTIFACT_MAX_COUNT`, `ARTIFACT_MAX_TOTAL_BYTES`). On the native macOS and Windows builds the browser already shares your filesystem and its own Downloads folder, so download capture and the sidebar shortcut do not apply there.

### Changed
- **Bundles the CloakBrowser 0.6.0 engine.**

## [0.1.5] - 2026-08-30

### Fixed
- **Profiles failed to launch on some Windows systems with a "Failed to launch browser" error.** On a Windows console using a non-Unicode (legacy) codepage, a status message printed while fetching the stealth binary could abort every launch. This build bundles the updated CloakBrowser engine (0.5.10), which makes that output safe so the launch always proceeds.

## [0.1.4] - 2026-08-21

### Fixed
- **Memory leak when a browser closed on its own.** If a browser exited outside the Stop button (a crash, or closing Chrome from inside the profile window), a helper process was left running and holding around 130 MB. These built up over time on a long-running manager. The manager now releases it on that path as well.

### Added
- **License and seat limits now surface in a banner.** When a profile fails to launch because the plan's concurrent-session limit is reached or the license key is invalid, the Manager shows a dismissible top banner with an Upgrade link instead of failing silently.
- **Automated multi-architecture Docker releases.** Version tags now build Linux AMD64 and ARM64 images on native GitHub-hosted runners, combine them under one Docker tag, and publish both the release version and `latest` alongside the Windows and macOS installers.

### Changed
- **Safer release validation.** Docker architecture digests, provenance, and the combined manifest are validated before publication, and `latest` is promoted only from a complete verified release. Release tags are validated as canonical semantic versions, and workflow dependencies are pinned to immutable revisions.

## [0.1.3] - 2026-08-19

### Fixed
- **macOS app failed to launch profiles on a fresh machine.** On a Mac that had never run CloakBrowser before, launching a profile with a license key set could fail with an internal library-loading error while the app fetched the stealth binary. The macOS build now bundles a self-contained TLS library, so the download works on a clean machine and profiles launch as expected. (Intel and Apple Silicon.)

### Changed
- **Dropped a redundant browser launch flag.** The Manager no longer passes an extra Chromium flag at launch; the CloakBrowser engine already handles that behavior internally, so the flag added nothing.

## [0.1.2] - 2026-08-19

### Fixed
- **First launch on a fresh Windows machine no longer fails.** The packaged app has no console, so a status message printed during the first stealth-binary download could abort the launch on some systems. Startup output is now handled safely and the launch proceeds.

### Added
- **Update notification.** When a newer Manager release is available, a dismissible banner appears at the top of the app; clicking Download opens the release page in your default browser. The check is fail-soft and cached, so it never delays or interferes with normal use.
- **Richer diagnostics in `manager.log`.** Startup now records a one-line environment fingerprint (app version, OS, architecture, packaged-vs-source, license tier/plan, binary version, data directory). Uncaught errors from any background thread or task, and each profile launch's context (with proxy credentials redacted), are now logged with full detail, and output from the underlying CloakBrowser engine is mirrored into the log. This makes crash reports diagnosable from the log alone.

## [0.1.1] - 2026-08-19

### Added
- **Restore previous tabs on launch.** Each profile can reopen the tabs that were open when it was last stopped. Enabled by default; toggle it off per profile in the Behavior section.
- **Clone / duplicate a profile.** Copy an existing profile's full configuration and fingerprint into a fresh profile with its own `user_data_dir`, ready to launch independently.
- **Proxy test button.** Test a profile's proxy from the form and see the exit IP, geolocation, and latency before launching.
- **Last-browser-screenshot preview.** The profile shows a preview image captured from its last browser session.
- **Drag-and-drop reordering** of the profile list.
- **Profile reset.** Wipe a profile's browser state and re-roll its fingerprint in one action.
- **Transient confirmation on form buttons.** Save and Reset now show an inline "Saved" / "Reset done" confirmation.

### Changed
- README: restored the "Browser Profile Manager" headline and tightened the tagline.

## [0.1.0] - 2026-08-19

### Added
- **Native desktop app for macOS and Windows.** Installers bundle the Manager and stealth Chromium binary into a single application, so end users no longer need Python, Node, git, or a build step. Runs the browser directly on the host while the existing Linux Docker/KasmVNC server mode is preserved. Run-from-source (`run.py`) stays available for developers. The builds are unsigned for now — on first launch macOS needs a one-time Gatekeeper approval and Windows a SmartScreen click-through (see the README).
- **Standalone application window.** The native app now opens in its own dedicated window (WKWebView on macOS, WebView2 on Windows) carrying the app icon, instead of a tab in your default browser. The window remembers its size and position between launches, and closing it cleanly stops the server and all running browsers. Relaunching the app focuses the existing window instead of starting a second copy. Both the packaged app and `run.py` share the same window code path.
- **In-app Settings panel.** A gear-icon panel lets you set the CloakBrowser Pro license key and release channel from inside the app; changes are hot-applied with no restart.
- **CloakBrowser Pro licensing wired app-wide.** A license key and release channel configured once (native Settings, or a `.env` for server mode) are passed to every profile launch so the Pro stealth binary is used. The binary is resolved and pre-downloaded at startup, keeping it off the launch path.
- **License tier and binary-version status badge** in the top bar, reporting the active tier and the real Chromium binary version.
- **Keyless empty-state prompt.** When no license key is set, the empty view shows a "No license key set" call-to-action with links to enter a key, get a free key, or view Pro plans, instead of the generic "Select a profile" text.
- **Quit / Power control.** A Power button cleanly stops the server and all running browsers and exits; the shutdown endpoint is same-origin (CSRF) guarded so no website can trigger it.
- **Unauthenticated `/api/health` probe** returning only `{"status": "ok"}` with no system details, for health checks.
- **Third-party cookie compatibility control** per profile (defaults on for new profiles).
- **Google set as the default search engine** for new profiles on first launch, with an opt-out toggle.
- GeoIP enabled by default for new profiles.

### Changed
- **`/api/status` now requires authentication.** It previously leaked running-session count, binary version, and profile totals to unauthenticated scanners; health checks now use the new `/api/health` probe instead.
- **Simplified profile configuration.** Removed obsolete override fields and moved unrestricted Chromium arguments under an Advanced section. Existing profiles are migrated automatically to the new schema.
- **Clipboard sync is now limited to the Linux VNC mode.** Clipboard controls are hidden and injection is skipped in the native macOS and Windows apps.
- Per-profile clipboard preferences are now persisted.

### Fixed
- Native launcher readiness poll now targets `/api/health`, fixing a startup hang where the app never opened the browser when an auth token was set.
