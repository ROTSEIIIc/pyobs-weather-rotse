"""Allsky cameras: the latest images of each camera (e.g. the camera image, a north-up view, a cloud map), shown
together with the latest value of a sensor.

Cameras are configured in the admin (:class:`~pyobs_weather.weather.models.AllskyCamera`). The server fetches the
images on demand and caches the latest one for ``ALLSKY_CACHE_SECONDS``, so the browser only ever talks to
pyobs-weather (the cameras need not be reachable from it) and nothing is fetched while nobody is looking. Only the
latest image is kept; the camera software keeps its own history. Image URLs come from the database only, never
from the request.

Each camera's ``last_image`` is the newest ``Last-Modified`` among its images (a web server sends the file's time;
pyobs-allsky-cloudcover the time of its newest camera image, also on placeholders), so the page can say how old
the camera's latest image is.
"""

import logging
import time
from email.utils import parsedate_to_datetime

import requests
from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, HttpResponseNotFound, JsonResponse

from pyobs_weather.settings import INFLUXDB_BUCKET, INFLUXDB_ORG
from pyobs_weather.weather.influx import get_client
from pyobs_weather.weather.models import AllskyCamera, AllskyImage

log = logging.getLogger(__name__)

# response headers of the camera passed on to the browser (e.g. a camera service marking a stand-in image)
PASSED_HEADERS = ("X-Placeholder", "Last-Modified")

# how far back to look for the camera's sensor value, so an old value is shown (as stale) instead of nothing
SENSOR_LOOKBACK_HOURS = 24


def _latest_value(sensor):
    """Latest value of ``sensor`` within SENSOR_LOOKBACK_HOURS, or None."""
    if not settings.USE_INFLUX:
        value = sensor.value_set.order_by("-time").first()
        if value is None:
            return None
        return {"time": value.time.strftime("%Y-%m-%dT%H:%M:%SZ"), "value": value.value}
    try:
        query = f"""
            from(bucket:"{INFLUXDB_BUCKET}")
                |> range(start: -{SENSOR_LOOKBACK_HOURS}h)
                |> filter(fn:(r) => r._measurement == "{sensor.station.code}")
                |> filter(fn:(r) => r._field == "{sensor.type.code}")
                |> last()
            """
        result = get_client().query_api().query(org=INFLUXDB_ORG, query=query)
        values = result.to_values(columns=["_time", "_value"])
    except Exception:
        log.exception("Could not read the latest value of %s", sensor)
        return None
    if not values:
        return None
    return {"time": values[0][0].strftime("%Y-%m-%dT%H:%M:%SZ"), "value": values[0][1]}


def _http_time(value):
    """Unix time of an HTTP date header, or None."""
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError):
        return None


def _last_image(images):
    """ISO time of the newest image (by ``Last-Modified``) among ``images``, or None. Uses the image cache, so the
    browser's image requests right after are served from it."""
    times = []
    for image in images:
        entry, _ = _fetch(image)
        if entry and entry.get("last_modified"):
            times.append(entry["last_modified"])
    if not times:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(max(times)))


def _fetch(image: AllskyImage):
    """(entry, error) for an image, from the cache while it is fresh; entry has content, content_type, headers and
    fetched_at. If the camera can't be reached, the last good image is returned along with the error."""
    key = f"allsky:{image.id}:{image.url}"
    cached = cache.get(key)
    if cached and time.time() - cached["fetched_at"] < settings.ALLSKY_CACHE_SECONDS:
        return cached, None
    try:
        res = requests.get(image.url, timeout=10)
        res.raise_for_status()
    except requests.RequestException as e:
        log.warning("Allsky image %s: %s", image, e)
        return cached, str(e)
    entry = {
        "content": res.content,
        "content_type": res.headers.get("Content-Type", "image/jpeg"),
        "headers": {h: res.headers[h] for h in PASSED_HEADERS if h in res.headers},
        "fetched_at": time.time(),
        "last_modified": _http_time(res.headers.get("Last-Modified")),
    }
    # keep it well beyond the refresh time, as a fallback while the camera is unreachable
    cache.set(key, entry, timeout=24 * 3600)
    return entry, None


def allsky_list(request):
    cameras = []
    for camera in (
        AllskyCamera.objects.filter(active=True)
        .select_related("sensor__station", "sensor__type")
        .prefetch_related("images")
    ):
        sensor = None
        if camera.sensor is not None:
            s = camera.sensor
            sensor = {
                "station": s.station.code,
                "station_name": s.station.name,
                "code": s.type.code,
                "name": s.type.name,
                "unit": s.type.unit,
                "latest": _latest_value(s),
            }
        cameras.append(
            {
                "code": camera.code,
                "name": camera.name,
                "link": camera.link_url or None,
                "description": camera.description,
                "images": [{"id": image.id, "name": image.name} for image in camera.images.all()],
                "last_image": _last_image(camera.images.all()),
                "sensor": sensor,
            }
        )
    return JsonResponse({"refresh_seconds": settings.ALLSKY_CACHE_SECONDS, "cameras": cameras})


def allsky_image(request, code: str, image_id: int):
    image = AllskyImage.objects.filter(id=image_id, camera__code=code, camera__active=True).first()
    if image is None:
        return HttpResponseNotFound("Unknown camera or image")
    entry, error = _fetch(image)
    if entry is None:
        return HttpResponse(f"Camera not reachable: {error}", status=502, content_type="text/plain")
    response = HttpResponse(entry["content"], content_type=entry["content_type"])
    for header, value in entry.get("headers", {}).items():
        response[header] = value
    response["Cache-Control"] = "no-store"
    response["X-Fetched-At"] = str(int(entry["fetched_at"]))
    if error:
        response["X-Fetch-Error"] = error[:200]
    return response
