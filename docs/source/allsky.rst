Allsky page
###########

The **Allsky** page shows the latest images of each configured allsky camera (for example the camera image, a
north-up view and a cloud map), side by side and the same size, with the age of the camera's latest image and,
while it is current, the latest value of one sensor (for example a cloud cover). Clicking an image opens it large; the arrow keys step through the camera's images and Escape closes
it. The page appears in the sidebar as soon as at least one active camera is configured.

pyobs-weather doesn't take or store images itself: the camera software (e.g. indi-allsky, or a cloud-cover service
such as pyobs-allsky-cloudcover) keeps its own history, timelapses and keograms. The server only fetches the
current image when someone looks at the page and keeps it for ``ALLSKY_CACHE_SECONDS`` (see
:doc:`configuration`), so

* the cameras only need to be reachable from the pyobs-weather server, not from the observers' browsers,
* nothing is fetched while nobody is looking, and
* if a camera stops answering, the last good image is shown (with an ``X-Fetch-Error`` header) until the cache
  entry expires after a day.

Cameras should serve an image even when they have nothing current to show (e.g. a stand-in saying "daytime analysis
is off"); an ``X-Placeholder`` response header from the camera is passed on.

Setting up cameras
******************

Cameras are configured in the admin panel under *Weather → Allsky cameras*, like weather stations, each with its
images edited on the same page:

``code``
    Short identifier used in the image URLs (letters, digits, ``-``, ``_``).
``name``
    Shown as the card title.
images (``name``, ``url``, ``order``)
    Each image the camera offers (JPEG or PNG), fetched by the server: e.g. "Camera image", "Sky (north up)",
    "Cloud map". Shown in ``order``.
``link_url`` (optional)
    The camera's own web page, linked from the card.
``description`` (optional)
    Text shown below the images, e.g. what the camera sees and how to read the analysis image.
``sensor`` (optional)
    A sensor whose latest value is shown in the card header while it is less than 15 minutes old (hidden
    otherwise, e.g. a cloud cover that is only measured at night).
``order``, ``active``
    Position on the page, and whether the camera is shown.

Example, for a camera whose cloud cover comes in through a JSON station ``allsky_clouds`` with a ``clouds`` sensor::

    from pyobs_weather.weather.models import AllskyCamera, AllskyImage, Sensor
    camera, _ = AllskyCamera.objects.update_or_create(code="mast", defaults=dict(
        name="Weather mast",
        link_url="https://allsky-host/indi-allsky/",
        sensor=Sensor.objects.get(station__code="allsky_clouds", type__code="clouds"),
    ))
    for order, (name, path) in enumerate([("Sky (north up)", "sky.png"), ("Cloud map", "cloud_map.png")]):
        AllskyImage.objects.update_or_create(camera=camera, name=name, defaults=dict(
            url=f"http://allsky-host:8083/{path}", order=order))

Allsky API
**********

See :doc:`api` (``/api/allsky/``).
