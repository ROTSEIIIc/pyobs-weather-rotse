import csv
from datetime import datetime, timedelta, timezone
import dateutil.parser
from astroplan import Observer
from astropy.coordinates import EarthLocation
from astropy.time import Time, TimeDelta
import astropy.units as u
from django.conf import settings
from django.db.models import F
from django.http import JsonResponse, HttpResponseNotFound, HttpResponseBadRequest, HttpResponse, StreamingHttpResponse
import numpy as np

from pyobs_weather.settings import INFLUXDB_MEASUREMENT_AVERAGE
from pyobs_weather.fork import FORK_RELEASE
from pyobs_weather.version import VERSION
from pyobs_weather.weather.models import AllskyCamera, ForecastEmbed, Station, Sensor, SensorType, GoodWeather
from pyobs_weather.weather.tasks import create_evaluator
from pyobs_weather.weather.influx import read_sensor_values, read_sensor_value


def _sensor_types_for_codes(codes):
    # fetch all matching sensor types in one query, then reorder to match the configured codes
    by_code = {t.code: t for t in SensorType.objects.filter(code__in=codes)}
    return [by_code[code] for code in codes if code in by_code]


def _sensor_limits(sensor) -> list:
    """Return the limit areas defined by a sensor's evaluators.

    Each evaluator may expose an ``areas()`` method (danger/warning bands, e.g. Schmitt
    trigger thresholds); those are used to shade the plots and can be shown as text.
    """
    areas = []
    for evaluator in sensor.evaluators.all():
        eva = create_evaluator(evaluator)
        if hasattr(eva, "areas"):
            areas.extend(eva.areas())
    return areas


def config(request):
    # sensor types for current values and plots
    value_types = _sensor_types_for_codes(settings.WEATHER_SENSORS)
    plot_types = _sensor_types_for_codes(settings.WEATHER_PLOTS)

    # observer location
    location = EarthLocation(
        lon=settings.OBSERVER_LOCATION["longitude"] * u.deg,
        lat=settings.OBSERVER_LOCATION["latitude"] * u.deg,
        height=settings.OBSERVER_LOCATION["elevation"] * u.m,
    )
    lon = location.lon.to_string(sep="°'\"", precision=1)
    lon = lon[1:] + " W" if lon[0] == "-" else lon + " E"
    lat = location.lat.to_string(sep="°'\"", precision=1)
    lat = lat[1:] + " S" if lat[0] == "-" else lat + " N"

    return JsonResponse(
        {
            "site": settings.OBSERVER_NAME,
            "title": settings.WINDOW_TITLE,
            "root_url": settings.ROOT_URL,
            # ROTSE fork: upstream version + our release, e.g. "2.2.5-rotse.3", so it is clear this is not upstream
            "version": f"{VERSION}-{FORK_RELEASE}",
            "value_types": [{"code": t.code, "name": t.name, "unit": t.unit} for t in value_types],
            "plot_types": [{"code": t.code, "name": t.name, "unit": t.unit} for t in plot_types],
            "location": {"longitude": lon, "latitude": lat, "elevation": location.height.value},
            # lets the frontend hide the login link entirely when Keycloak isn't configured
            # (e.g. local dev)
            "keycloak_enabled": bool(settings.PYOBS_AUTH.get("SERVER_URL")),
            # the frontend shows the Allsky page only when cameras are configured
            "allsky_enabled": AllskyCamera.objects.filter(active=True).exists(),
            # and the Forecast page only when embeds are configured
            "forecast_enabled": ForecastEmbed.objects.filter(active=True).exists(),
        }
    )


def me(request):
    # current session's auth state, for the frontend to show/hide login-gated UI
    if request.user.is_authenticated:
        return JsonResponse({"authenticated": True, "username": request.user.username})
    return JsonResponse({"authenticated": False, "username": None})


def stations_list(request):
    # get list of stations and return them
    stations = Station.objects.filter(active=True).values("name", "code", "history")
    return JsonResponse(list(stations), safe=False)


def station_detail(request, station_code):
    # get station
    station = Station.objects.get(code=station_code)
    if station is None:
        return HttpResponseNotFound("Station not found.")

    # get list of sensors
    sensors = []
    for sensor in Sensor.objects.filter(station=station, active=True):
        # get latest value
        value = read_sensor_value(sensor)

        # append
        sensors.append(
            {
                "name": sensor.type.name,
                "code": sensor.type.code,
                "value": None if value is None else value["value"],
                "time": None if value is None else value["time"],
            }
        )

    # return all
    return JsonResponse({"name": station.name, "code": station.code, "sensors": list(sensors)})


def sensor_detail(request, station_code, sensor_code):
    # get station and sensor
    station = Station.objects.get(code=station_code)
    if station is None:
        return HttpResponseNotFound("Station not found.")
    sensor = Sensor.objects.get(type__code=sensor_code, station=station)
    if sensor is None:
        return HttpResponseNotFound("Sensor not found.")

    # get latest value
    value = read_sensor_value(sensor)

    # return it
    return JsonResponse(
        {
            "name": sensor.type.name,
            "code": sensor.type.code,
            "value": None if value is None else value["value"],
            "unit": sensor.type.unit,
            "time": None if value is None else value["time"],
            "good": sensor.good,
            "since": sensor.since,
        }
    )


def current(request):
    # get average station
    station = Station.objects.get(code=INFLUXDB_MEASUREMENT_AVERAGE)
    if station is None:
        return HttpResponseNotFound("Could not access current weather.")

    # loop all sensors
    sensors = {}
    time = None
    for sensor in Sensor.objects.filter(active=True, station__active=True):
        # create, if necessary
        if sensor.type.code not in sensors:
            sensors[sensor.type.code] = {"good": None, "value": None}

        # set it
        if sensor.good is not None:
            # if current value is None, set it with new one, otherwise and it
            if sensors[sensor.type.code]["good"] is None:
                sensors[sensor.type.code]["good"] = sensor.good
            else:
                sensors[sensor.type.code]["good"] = sensor.good and sensors[sensor.type.code]["good"]

        # is average sensor?
        if sensor.station == station:
            # get latest value
            value = read_sensor_value(sensor)

            # set it
            sensors[sensor.type.code]["value"] = None if value is None else value["value"]
            if value is not None and "time" in value:
                time = value["time"]

    # totally good?
    good = True
    for sensor in sensors.values():
        if sensor["good"] is not None:
            good = good and sensor["good"]

    # return all
    return JsonResponse({"time": time, "good": good, "sensors": sensors})


def history_types(request):
    # loop sensors
    qs = Sensor.objects.filter(station__history=True, active=True).values("type__code")
    types = list(set(v["type__code"] for v in qs))
    return JsonResponse(types, safe=False)


def history(request, sensor_type):
    # get sensor_type
    st = SensorType.objects.get(code=sensor_type)
    if st is None:
        return HttpResponseNotFound("Could not find sensor type.")

    # start and end
    start = request.GET.get("start", None)
    end = request.GET.get("end", None)

    # parse [ROTSE patch: UTC-normalised range + coarser windows for long ranges]
    try:
        start, end = _parse_plot_range(start, end)
    except ValueError as e:
        return HttpResponseBadRequest(str(e))
    every_s = _plot_window_seconds(start, end)

    # loop all sensors of that type
    stations = []
    areas = []
    for sensor in Sensor.objects.filter(type=st, active=True, station__history=True, station__active=True):
        # get data
        values = read_sensor_values(sensor=sensor, start=start, end=end, agg_type="mean", every_s=every_s)
        values_min = read_sensor_values(sensor=sensor, start=start, end=end, agg_type="min", every_s=every_s)
        values_max = read_sensor_values(sensor=sensor, start=start, end=end, agg_type="max", every_s=every_s)

        # combine
        data = [
            {
                "time": v["time"],
                "value": v["value"],
                "min": vmin["value"],
                "max": vmax["value"],
            }
            for v, vmin, vmax in zip(values, values_min, values_max)
        ]

        # got average sensor?
        if sensor.station.code == INFLUXDB_MEASUREMENT_AVERAGE:
            # loop all evaluators for this sensor to define coloured areas in plot
            areas.extend(_sensor_limits(sensor))

        # else store it
        else:
            stations.append(
                {
                    "code": sensor.station.code,
                    "name": sensor.station.name,
                    "color": sensor.station.color,
                    "data": data,
                }
            )

    return JsonResponse(
        {
            "stations": stations,
            "areas": areas,
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "window_s": every_s,
        },
        safe=False,
    )


# [ROTSE patch] plot range helpers
_PLOT_MAX_POINTS = 1500
_PLOT_WINDOWS_S = [60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400]
_PLOT_MAX_RANGE = timedelta(days=400)


def _parse_plot_range(start, end):
    """Parse optional ISO start/end (default: last 24h) into aware UTC datetimes."""
    if start is not None and end is not None:
        try:
            start = dateutil.parser.parse(start)
            end = dateutil.parser.parse(end)
        except (ValueError, OverflowError):
            raise ValueError("Could not parse start/end.")
        start = start.replace(tzinfo=timezone.utc) if start.tzinfo is None else start.astimezone(timezone.utc)
        end = end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end.astimezone(timezone.utc)
    else:
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=1)
    if end <= start:
        raise ValueError("end must be after start.")
    if end - start > _PLOT_MAX_RANGE:
        raise ValueError("Range too long (max 400 days).")
    return start, end


def _plot_window_seconds(start, end):
    """Smallest 'nice' aggregation window that keeps a plot under _PLOT_MAX_POINTS points."""
    needed = (end - start).total_seconds() / _PLOT_MAX_POINTS
    for w in _PLOT_WINDOWS_S:
        if w >= needed:
            return w
    return _PLOT_WINDOWS_S[-1]


class _EchoBuffer:
    """A file-like object that hands back exactly what's written to it.

    Lets csv.writer drive a StreamingHttpResponse row by row rather than building the whole CSV
    text in one string. Note this only avoids that -- the Influx queries below and the resulting
    per-column dicts are still gathered eagerly before the response starts, so this isn't
    constant-memory streaming, just constant-memory *text assembly*.
    """

    def write(self, value):
        return value


def _parse_export_date(value):
    """Parse a start/end query param, normalizing to a naive UTC datetime.

    Raises ValueError (not dateutil's ParserError) on unparseable input, so callers can turn it
    into a 400 with a single except clause.
    """
    try:
        dt = dateutil.parser.parse(value)
    except (ValueError, OverflowError) as e:
        raise ValueError(str(e)) from e
    if dt.tzinfo is not None:
        # read_sensor_values() formats this with a bare 'Z' suffix (weather/influx.py), which
        # would silently drop any offset and query the wrong instant if left as-is
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def history_export(request, station_code):
    # login required -- the frontend also hides the entry point, but this is what's actually
    # enforced against someone hitting the URL directly
    if not request.user.is_authenticated:
        return HttpResponse("Login required to download historic data.", status=401)

    # get station; only ones with history are worth exporting, same set history()/history_types()
    # already restrict to
    try:
        station = Station.objects.get(code=station_code, active=True, history=True)
    except Station.DoesNotExist:
        return HttpResponseNotFound("Station not found.")

    # start and end are both required here -- unlike history(), there's no sensible implicit
    # "last 24h" default for an explicit export
    start_param = request.GET.get("start", None)
    end_param = request.GET.get("end", None)
    if start_param is None or end_param is None:
        return HttpResponseBadRequest("Both start and end are required.")
    try:
        start = _parse_export_date(start_param)
        end = _parse_export_date(end_param)
    except ValueError as e:
        return HttpResponseBadRequest(f"Could not parse start/end: {e}")

    # InfluxDB's range() stop is exclusive (weather/influx.py's read_sensor_values()), and a bare
    # 'YYYY-MM-DD' -- what <input type="date"> sends -- parses to midnight; without this, picking
    # e.g. end=2026-01-02 would silently exclude all of that day's data. Only bare dates get
    # bumped -- an explicit time in the input means the caller meant exactly that instant.
    end_query = end + timedelta(days=1) if ":" not in end_param else end
    if end_query <= start:
        return HttpResponseBadRequest("end must be after start.")

    # one mean/min/max column per active sensor on this station, keyed by timestamp so a gap in
    # one sensor's data doesn't misalign another's (real stations do go offline). Assumes each
    # active sensor on a station has a distinct type -- Sensor has no DB-level uniqueness
    # constraint on (station, type), so two sensors of the same type would emit duplicate headers;
    # every handler under weather/stations/ only ever creates one per type.
    columns = []
    all_times = set()
    for sensor in Sensor.objects.filter(station=station, active=True).select_related("type"):
        for agg_type in ("mean", "min", "max"):
            values = read_sensor_values(sensor=sensor, start=start, end=end_query, agg_type=agg_type)
            by_time = {v["time"]: v["value"] for v in values}
            all_times.update(by_time.keys())
            columns.append((f"{sensor.type.code}_{agg_type}", by_time))
    times = sorted(all_times)

    def rows():
        writer = csv.writer(_EchoBuffer())
        yield writer.writerow(["timestamp"] + [header for header, _ in columns])
        for t in times:
            row = [t] + ["" if (v := by_time.get(t)) is None else f"{v:.2f}" for _, by_time in columns]
            yield writer.writerow(row)

    response = StreamingHttpResponse(rows(), content_type="text/csv")
    filename = f"{station.code}_{start.date()}_{end.date()}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def sensors(request):
    # get all sensors
    data = Sensor.objects.filter(station__active=True, active=True)

    # add station and type
    data = data.annotate(station_code=F("station__code"), station_name=F("station__name"))
    data = data.annotate(type_code=F("type__code"), type_name=F("type__name"), unit=F("type__unit"))

    # order
    data = data.order_by("station_name", "type_name")

    # get values
    values = list(data.values())

    # add latest value and limits
    for i, sensor in enumerate(data):
        val = read_sensor_value(sensor)
        values[i]["value"] = None if val is None else val["value"]
        values[i]["time"] = None if val is None else val["time"]  # [ROTSE patch]
        values[i]["limits"] = _sensor_limits(sensor)

    # return all
    return JsonResponse(values, safe=False)


def timeline(request):
    # get location
    location = EarthLocation(
        lon=settings.OBSERVER_LOCATION["longitude"] * u.deg,
        lat=settings.OBSERVER_LOCATION["latitude"] * u.deg,
        height=settings.OBSERVER_LOCATION["elevation"] * u.m,
    )

    # get observer and now
    now = Time.now()
    observer = Observer(location=location)

    # night or day?
    is_day = observer.sun_altaz(now).alt.degree > 0.0

    # get sunset to start with
    sunset = observer.sun_set_time(now, which="next" if is_day else "previous")

    # list of events
    events = []
    events.append(sunset.isot)

    # twilight at sunset
    sunset_twilight = observer.sun_set_time(sunset, which="next", horizon=-12.0 * u.deg)
    events.append(sunset_twilight.isot)

    # twilight at sunrise
    sunrise_twilight = observer.sun_rise_time(sunset_twilight, which="next", horizon=-12.0 * u.deg)
    events.append(sunrise_twilight.isot)

    # sunrise
    sunrise = observer.sun_rise_time(sunset_twilight, which="next")
    events.append(sunrise.isot)

    # return all
    # [ROTSE patch] explicit "Z": browsers parse a bare isot string as *local* time
    return JsonResponse({"time": now.isot + "Z", "events": [e + "Z" for e in events]})


def good_weather(request):
    # [ROTSE patch] optional start/end (default: last 24 hours)
    try:
        start, end = _parse_plot_range(request.GET.get("start", None), request.GET.get("end", None))
    except ValueError as e:
        return HttpResponseBadRequest(str(e))

    # get changes in status within range, plus the state at its start
    changes = [
        {"time": g.time, "good": g.good}
        for g in GoodWeather.objects.filter(time__gt=start, time__lte=end).order_by("time").all()
    ]
    before = GoodWeather.objects.filter(time__lte=start).order_by("time").last()
    if before is not None:
        changes.insert(0, {"time": start, "good": before.good})

    # get location
    location = EarthLocation(
        lon=settings.OBSERVER_LOCATION["longitude"] * u.deg,
        lat=settings.OBSERVER_LOCATION["latitude"] * u.deg,
        height=settings.OBSERVER_LOCATION["elevation"] * u.m,
    )

    # get observer
    observer = Observer(location=location)

    # get solar elevation over the range
    t0 = Time(start)
    span = (end - start).total_seconds()
    n = int(min(1000, max(100, span / 600)))
    times = t0 + TimeDelta(np.linspace(0, span, n) * u.s)
    sun = [float(a) for a in observer.sun_altaz(times).alt.degree]

    # return all
    # explicit "Z": a bare isot string is parsed as *local* time by browsers
    return JsonResponse({"changes": changes, "sun": {"time": [t + "Z" for t in times.isot], "alt": sun}})
