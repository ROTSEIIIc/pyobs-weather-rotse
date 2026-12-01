# Allsky cameras page

## Status

Implemented as a patch on top of v2.2.5 and running on a test instance (ROTSE-IIIc weather mast, one camera:
a Pi Camera Module 3 Wide behind indi-allsky, cloud cover from pyobs-allsky-cloudcover). Not yet proposed upstream
as a PR. Backend tests (`AllskyViewTests`) and frontend unit tests (`lib/allsky.spec.ts`) pass.

## Motivation

Observers judging the sky look at the numbers in pyobs-weather and, separately, at one or more allsky camera web
pages (indi-allsky, a cloud-cover service, ...). Showing the latest image next to the cloud cover that is derived
from it makes the number easy to sanity-check (e.g. sun glare counted as clear sky) and puts everything in the one
place observers already have open. Camera Pis are often not reachable from observers' machines, while the
pyobs-weather server can reach them.

## Current state (before this feature)

pyobs-weather only knows weather stations (`Station`/`Sensor`), polled by Celery into InfluxDB. A cloud-cover
service can already feed a value in through a `JSON` station, but there is no place for images.

## Design

- **Models** (migration `0009`): `AllskyCamera` (`code`, `name`, `link_url`, `description`, optional FK `sensor`
  whose value is shown with the images, `order`, `active`) and `AllskyImage` (`camera`, `name`, `url`, `order`):
  a camera offers any number of images (camera image, north-up view, cloud map, ...). Configured in the admin
  (images inline on the camera page) like stations; no env/JSON config. (A first version had a fixed image +
  analysis image per camera; replaced before release, so still one migration.)
- **Images are proxied, not stored.** `GET /api/allsky/<code>/images/<id>/` fetches the configured URL on
  demand and caches the bytes in Django's cache for `ALLSKY_CACHE_SECONDS` (default 60). Nothing runs while
  nobody looks; no disk usage; the camera software keeps the history. On a fetch error the last good image is
  served (header `X-Fetch-Error`) for up to a day. URLs only come from the database (no open proxy). A camera's
  `X-Placeholder` header (its stand-in image for "nothing to show") and `Last-Modified` are passed on.
- **List** `GET /api/allsky/`: active cameras in order, with `last_image` (newest `Last-Modified` among the
  camera's images; the list fills the image cache, so the browser's image requests right after don't reach the
  camera again) and the linked sensor's latest value from the last 24 h.
- **Frontend**: `AllskyView.vue` at `/allsky`, sidebar link shown when `/api/config/` says `allsky_enabled`.
  One card per camera: its images in equal square tiles (two per row from md), "Last image N min ago"
  (highlighted after 15 min), the sensor value only while under 15 min old (no stale values or badges: a
  night-only cloud cover would look broken all day), link to the camera page, description. Clicking an image opens a lightbox (prev/next,
  arrow keys, Escape, backdrop click). Images reload every refresh period (cache-busting stamp).

## Open questions

- Cache is per process (default LocMemCache), so with several gunicorn workers a camera may be fetched once per
  worker per period. Fine for a few cameras; a shared cache (`CACHES`) would remove it.
- Should the page also show a short history (e.g. last N images or the camera's keogram)? Deliberately not:
  the camera software does this better.
- Stale threshold (15 min) is fixed; could become per camera.

## Work Plan

- [x] Models (camera + images) + inline admin + migration
- [x] `/api/allsky/` list and image proxy with cache and fallback
- [x] `allsky_enabled` in `/api/config/`
- [x] `AllskyView.vue` (equal tiles, lightbox), route, sidebar link, `lib/allsky.ts`
- [x] Backend and frontend tests
- [x] Docs (`docs/source/allsky.rst`, API and configuration reference), CHANGELOG
- [ ] Propose upstream (rebase onto current `develop`; it is independent of the local plots patch apart from
      context lines in `views.py`/`types.ts`)
