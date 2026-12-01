# ROTSE-IIIc fork of pyobs-weather

Fork of [pyobs/pyobs-weather](https://github.com/pyobs/pyobs-weather) for ROTSE-IIIc. Upstream is never
changed from here; anything worth sharing goes upstream as a separate pull request.

| Branch | What |
|---|---|
| `master` | mirror of `upstream/master`, never committed to directly |
| `rotse` | `master` + our changes, one commit per change. **This is what ocs-server runs.** |

Our changes on `rotse` (all written so they could be proposed upstream):

- Plots: shared time range, zoom/pan, server-side windowing, latest value/age/STALE per station, UT fixes.
- Allsky page: cameras and images in the admin, images proxied and cached by the server.
- Fixes: JSON station sensor creation (code-only fields, name/unit mismatch), `Switch.areas()` danger side.
- Forecast page: external forecast maps and widgets (e.g. Windy, meteoblue) embedded as iframes, set in the admin.
- Branding: ROTSE logo and "pyobs-weather v<upstream>-rotse.<n>" in the sidebar, so it is clearly not upstream.

Site deployment (docker compose, `init.sh` with our stations and evaluators): `rotse-ocs-setup`,
`setup/ocs-server/pyobs-weather/`.

## Versions and tags

Releases of the fork are tags on `rotse`, named **`v<upstream version>-rotse.<n>`**:

- `<upstream version>`: the upstream release `rotse` is based on (the version in `pyproject.toml`),
  e.g. `2.2.5`.
- `<n>`: our release number on that base, from 1. Every ROTSE-only change that should reach the server
  gets the next number: `v2.2.5-rotse.1`, `v2.2.5-rotse.2`, ...
- After merging a newer upstream release into `rotse`, the count starts again at 1: `v2.3.0-rotse.1`.
- Annotated tags (`git tag -a`), with a message listing what changed, made only after the tests pass.
  Never move or reuse a tag: the server is pinned to one.
- The release is also in `pyobs_weather/fork.py` (`FORK_RELEASE = "rotse.<n>"`): bump it in the last commit
  before the tag, so the UI shows the same `<upstream version>-rotse.<n>` as the tag (sidebar under the ROTSE
  logo). `pyproject.toml` keeps the upstream version, so merging upstream never conflicts there.

| Tag | Base | What |
|---|---|---|
| `v2.2.5-rotse.1` | upstream master 2026-12 (v2.2.5 + dependency updates) | plots, Allsky page, JSON station + `Switch.areas()` fixes |
| `v2.2.5-rotse.2` | same | + Forecast page (embedded forecast maps/widgets) |
| `v2.2.5-rotse.3` | same | + ROTSE logo, fork version in the sidebar |

The server (`rotse-ocs-setup`, `setup/ocs-server/pyobs-weather/README.md`) clones a tag, not the branch;
upgrading it means checking out the new tag there and rebuilding.

```bash
git switch rotse && git pull
# FORK_RELEASE in pyobs_weather/fork.py already says "rotse.2" and is committed
git tag -a v2.2.5-rotse.2 -m "ROTSE-IIIc release 2 on pyobs-weather v2.2.5: <what changed>"
git push origin v2.2.5-rotse.2
```

## Updating from upstream

```bash
git fetch upstream
git switch master && git merge --ff-only upstream/master && git push origin master
git switch rotse && git merge master          # resolve conflicts here, then test, then tag v<new>-rotse.1
```

Test before pushing `rotse` (Python 3.12 as in the Docker image; 3.13+ fails on upstream's `telnetlib`):

```bash
SQL_ENGINE=django.db.backends.sqlite3 SQL_DATABASE=/tmp/pw-test.sqlite3 \
    uv run --python 3.12 --group dev python manage.py test pyobs_weather
cd frontend-vue && npm ci && npm run test:unit && npm run build
```

Merge rather than rebase: `rotse` is pushed and the server builds from it.
