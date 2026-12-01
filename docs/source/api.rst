REST API Reference
###################

Mounted under ``/api/``, all endpoints return JSON. Every endpoint below is readable without
logging in; none of them currently require authentication (Keycloak login, see
:doc:`configuration`, only gates access to the login flow itself — nothing yet checks
``request.user`` on these views).

Config
******

``GET /api/config/`` — site name, window title, root URL, app version, the configured
``value_types``/``plot_types`` (see :doc:`configuration`), the observer location, whether
Keycloak login is configured (``keycloak_enabled``), whether allsky cameras are configured
(``allsky_enabled``) and whether forecast embeds are configured (``forecast_enabled``). This is what the Vue
frontend bootstraps itself from.

Forecast embeds
***************

``GET /api/forecast/`` — the active embeds of the Forecast page (see :doc:`forecast`), in page order. ``link`` is
``link_url``, or the embed URL if none is set::

    {"embeds": [{"id": 1, "name": "Clouds (ECMWF)", "url": "https://embed.windy.com/embed.html?...",
                 "link": "https://www.windy.com/", "height": 380, "full_width": false, "description": "Windy.com"}]}

Allsky cameras
**************

``GET /api/allsky/`` — the active allsky cameras (see :doc:`allsky`) with their images, in page order, and how
often the images are refreshed::

    {
        "refresh_seconds": 60,
        "cameras": [
            {"code": "mast", "name": "Weather mast", "link": "https://allsky-host/indi-allsky/",
             "description": "...", "images": [{"id": 3, "name": "Sky (north up)"}, {"id": 4, "name": "Cloud map"}],
             "last_image": "2026-11-13T09:35:12Z",
             "sensor": {"station": "allsky_clouds", "station_name": "Allsky cloud cover", "code": "clouds",
                        "name": "Cloud cover", "unit": "%",
                        "latest": {"time": "2026-11-13T09:33:56Z", "value": 78.9}}}
        ]
    }

``sensor`` is ``null`` if the camera has none, and ``latest`` is ``null`` without a value in the last 24 h.

``GET /api/allsky/<code>/images/<id>/`` — the latest version of one of the camera's images, fetched by the server
and cached for ``ALLSKY_CACHE_SECONDS``. ``404`` for an unknown or inactive camera or an image of another camera;
``502`` if the camera can't be reached and no earlier image is cached. A cached image served because the camera is
unreachable carries an ``X-Fetch-Error`` header; ``X-Fetched-At`` is the Unix time it was fetched; the camera's
``X-Placeholder`` and ``Last-Modified`` headers, if any, are passed on. A camera's ``last_image`` in the list is
the newest ``Last-Modified`` among its images (null if they send none).

Authentication
**************

``GET /api/me/`` — the current session's login state: ``{"authenticated": bool, "username": str
or null}``. The actual login/logout flow is a set of plain (non-JSON) views mounted at
``/accounts/keycloak/`` by `pyobs-auth <https://github.com/pyobs/pyobs-auth>`_ — ``login/`` starts
the Keycloak redirect, ``callback/`` completes it, and ``logout/`` (POST only) ends the session.

Current weather
****************

``GET /api/current/`` — current values for all sensor types, and whether each is "good"::

    $ http https://weather.example.com/api/current/

    {
        "time": "2020-02-13T10:44:29.302Z",
        "good": false,
        "sensors": {
            "humid": {"good": true, "value": 15.75},
            "skytemp": {"good": false, "value": -19.43},
            "windspeed": {"good": true, "value": 32.21}
        }
    }

A sensor's ``good`` is ``null`` if it has no evaluator attached (see :doc:`architecture`); the
top-level ``good`` is the AND of every non-null sensor.

Stations
********

``GET /api/stations/`` — list of active stations (``code``, ``name``).

``GET /api/stations/<station_code>/`` — that station's sensors, each with its latest value and
timestamp.

``GET /api/stations/<station_code>/<sensor_code>/`` — a single sensor's latest value, plus
``good``, ``since``, and ``unit``.

``GET /api/sensors/`` — flat list of every active sensor across every station, with station/type
metadata, latest value, and evaluator limit areas (used to shade plots) inlined.

History
*******

``GET /api/history/`` — list of sensor-type codes that have history available.

``GET /api/history/<sensor_type>/`` — history for one sensor type across all history-enabled
stations, from InfluxDB. Accepts ``start``/``end`` query params (default: last 24h)::

    $ http https://weather.example.com/api/history/temp/

    {
        "stations": [
            {
                "code": "monet",
                "name": "MONET",
                "color": "#...",
                "data": [
                    {"time": "2020-02-13T10:50:00Z", "value": 25.7, "min": 25.1, "max": 26.0}
                ]
            }
        ],
        "areas": [...]
    }

``areas`` are the evaluator-defined danger/warning bands for the synthetic "Average" station's
sensor of this type (see :doc:`evaluators/index`), used to shade the plot.

``GET /api/history/goodweather/`` — good/bad status changes over the last 24h, as
``[{"time": ..., "good": ...}, ...]``.

Timeline
********

``GET /api/timeline/`` — sunset, -12° (astronomical) twilight at sunset, -12° twilight at
sunrise, and sunrise, for the observer location, as ISO timestamps — used to shade day/night on
the frontend's plots.
