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

Site deployment (docker compose, `init.sh` with our stations and evaluators): `rotse-ocs-setup`,
`setup/ocs-server/pyobs-weather/`.

## Updating from upstream

```bash
git fetch upstream
git switch master && git merge --ff-only upstream/master && git push origin master
git switch rotse && git merge master          # resolve conflicts here, then test
```

Test before pushing `rotse` (Python 3.12 as in the Docker image; 3.13+ fails on upstream's `telnetlib`):

```bash
SQL_ENGINE=django.db.backends.sqlite3 SQL_DATABASE=/tmp/pw-test.sqlite3 \
    uv run --python 3.12 --group dev python manage.py test pyobs_weather
cd frontend-vue && npm ci && npm run test:unit && npm run build
```

Merge rather than rebase: `rotse` is pushed and the server builds from it.
