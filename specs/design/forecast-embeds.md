# Forecast embeds

Status: implemented (ROTSE fork, 2026-12). Page: `/forecast`, docs: `docs/source/forecast.rst`.

## Problem

Observers want forecast maps, satellite views and provider widgets next to the station data, without leaving
pyobs-weather. Fetching provider images on the server (as the Allsky page does) is often against the providers'
terms, needs API keys, loses interactivity and costs the site's bandwidth.

## Design

- Model `ForecastEmbed` (name, https URL, optional `link_url`, height 150-2000 px, description, order, active),
  edited in the admin like stations. No migration of existing data.
- `GET /api/forecast/` lists the active embeds; `forecast_enabled` in `/api/config/` shows the sidebar link only
  when there is something to show.
- The page renders each embed as a full-width iframe with a header (title, host, "open" link) and the description
  below (attribution). `loading="lazy"`, `sandbox="allow-scripts allow-same-origin allow-popups
  allow-popups-to-escape-sandbox"` (no top navigation), `referrerpolicy="strict-origin-when-cross-origin"`.
- https only, checked in the model and again in the frontend (an http frame would be mixed content anyway).

Layout: two embeds per row on wide screens (`full_width` for one per row), default height 380 px, kept small on
purpose: the page is a quick look, the "open" link leads to the full provider page. A weekly forecast is just
another embed (e.g. a provider's forecast widget), not drawn by pyobs-weather itself.

## Consequences

- The server never contacts the providers; the viewer's browser needs internet.
- Whether a URL can be framed is the provider's decision (`X-Frame-Options`, CSP `frame-ancestors`): use official
  embed/widget URLs. A blocked frame shows the browser's empty/refused frame; the "open" link still works.
- Provider terms (attribution, non-commercial use) are the operator's responsibility; the description holds the
  attribution.
