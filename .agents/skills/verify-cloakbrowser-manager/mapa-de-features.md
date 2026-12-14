# Keeping the feature map honest

Part of [`SKILL.md`](./SKILL.md). Read it when a PR changes a user-facing feature.

`features/` is the maintained record of what can be verified and how. **Any PR that changes a user-facing feature updates its file in `features/` (the sub-feature ID, the journey that drives it, the proof), or says "feature map unchanged" in the PR body.** User-facing means anything a person sees or presses in the panel (`frontend/src/`: the sidebar, the profile form, Launch/Stop, Configurações and its sections, the quit screen) and the API routes the panel calls (`backend/*_routes.py`, `backend/main.py`).

A new screen or button gets, in the same PR: its sub-feature line in the right feature file (or a new feature file listed in `features/README.md`), and a journey in `scripts/jornadas.py` when it can run with the test engine. When it cannot (licensed engine, two Macs, the network), mark it **(no journey)** with the reason, as the existing files do.

The Verificação workflow (`.github/workflows/verificacao.yml`) runs every journey on Linux, Windows and macOS for PRs that touch `backend/`, `frontend/` or this skill, and keeps the evidence as an artifact (`verificacao-<system>`). It checks that the mapped journeys still pass; it does not check that a new feature was mapped. That stays a review rule.

For a periodic audit of the whole map against the code and a live run, use `/maintain-verification-skill` (see `AGENTS.md`).

## Limits

- Nothing enforces the "update `features/` or say unchanged" rule automatically; review does.
