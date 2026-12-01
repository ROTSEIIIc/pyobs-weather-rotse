# CLAUDE.md

Entry points for working in this repo.

## What this is

`pyobs-weather` aggregates data from several weather stations. Rules can be defined for when
weather is considered "good"; provides both a web frontend (Vue, in `frontend-vue/`) and an API.
Django + Celery + InfluxDB. Full installation, configuration, architecture, and REST API reference
live in [`docs/source/`](docs/source/) (Sphinx —
`cd docs && uv run --with sphinx --with sphinx-rtd-theme make html`).

## Design history and planning

This repo keeps its own local design docs, plans, and ADRs: `specs/plans/` (checklist-style;
folds into `design/` once shipped), `specs/design/` (living, one per feature), and `specs/adrs/`
(MADR-lite decision records) — see `specs/index.md` for the current lists. `pyobs-core`'s
`specs/` is the reference for the full fleet-wide convention (it additionally has `steering/`)
and holds any cross-repo docs that happen to touch this repo, tagged with a `Repos:` line.

## Tooling

- Backend: Django, managed via `uv` (`uv sync --group dev`)
- Format: `black` (config in `pyproject.toml`)
- No ruff/pyrefly config in this repo yet
- Frontend: Vue/Vite in `frontend-vue/` (`npm install`, `npm run dev`, `npm run build`)

## ROTSE-IIIc fork

This clone is the ROTSE-IIIc fork (origin `ROTSEIIIc/pyobs-weather`, upstream `pyobs/pyobs-weather`); details in
`ROTSE.md`.

- Work on `rotse` (default branch); `master` only mirrors `upstream/master`, never commit to it.
- One commit per change, written upstream-ready (tests, docs, CHANGELOG `Unreleased`), so it can be offered
  upstream later. Never push to `upstream`.
- Bring in upstream by merging `master` into `rotse` (no rebase: `rotse` is pushed and the server builds from
  its tags).
- Releases: annotated tags `v<upstream version>-rotse.<n>` on `rotse` (`v2.2.5-rotse.1`, then `-rotse.2`, ...;
  back to `.1` after merging a new upstream release). Tag only after the tests pass; never move a tag. Keep the
  table in `ROTSE.md` up to date.
- Before tagging, set `FORK_RELEASE` in `pyobs_weather/fork.py` to the new `rotse.<n>` (the UI shows
  `<upstream version>-<FORK_RELEASE>`). Never change the version in `pyproject.toml` (upstream's).
- Fork-only UI bits are marked `[ROTSE fork]` (logo in `App.vue`/`style.css`, `fork.py`).
- Tests: backend on Python 3.12 (as the Docker image; 3.13+ fails on upstream's `telnetlib`), frontend
  `npm run test:unit` + `npm run build` in `frontend-vue/`.
