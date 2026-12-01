import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import requests

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from django.core.exceptions import ValidationError

from pyobs_weather.weather.models import AllskyCamera, AllskyImage, ForecastEmbed, Sensor, SensorType, Station, Value


class _TestStationHandler:
    """Minimal station handler for tests.

    Station.save() calls get_class(class_name)(station=...).create_sensors(), and every real
    handler lives under pyobs_weather.weather.stations, whose __init__.py unconditionally
    imports mcdtelnet -- which imports the stdlib telnetlib module, removed in Python 3.13. That's
    a pre-existing bug unrelated to this endpoint, so this handler stays outside that package
    entirely rather than depending on a fix for it.
    """

    def __init__(self, station, **kwargs):
        self._station = station

    def create_sensors(self):
        for code, name, unit in [
            ("temp", "Temperature", "°C"),
            ("humid", "Relative humidity", "%"),
        ]:
            sensor_type, _ = SensorType.objects.get_or_create(code=code, defaults={"name": name, "unit": unit})
            Sensor.objects.get_or_create(station=self._station, type=sensor_type)


class MeViewTests(TestCase):
    def test_anonymous_user_is_not_authenticated(self):
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"authenticated": False, "username": None})

    def test_logged_in_user_is_authenticated(self):
        user = User.objects.create_user(username="someone", password="secret")
        self.client.force_login(user)

        response = self.client.get(reverse("me"))

        self.assertEqual(json.loads(response.content), {"authenticated": True, "username": "someone"})


class HistoryExportViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.station = Station.objects.create(
            code="teststation",
            name="Test Station",
            class_name="pyobs_weather.api.tests._TestStationHandler",
            history=True,
            active=True,
        )
        cls.no_history_station = Station.objects.create(
            code="nohistory",
            name="No History Station",
            class_name="pyobs_weather.api.tests._TestStationHandler",
            history=False,
            active=True,
        )

    def _login(self):
        user = User.objects.create_user(username="someone", password="secret")
        self.client.force_login(user)

    def _url(self, code):
        return reverse("history_export", args=[code])

    def test_anonymous_user_gets_401(self):
        response = self.client.get(self._url("teststation"), {"start": "2026-01-01", "end": "2026-01-02"})
        self.assertEqual(response.status_code, 401)

    def test_missing_dates_returns_400(self):
        self._login()
        response = self.client.get(self._url("teststation"))
        self.assertEqual(response.status_code, 400)

    def test_station_without_history_returns_404(self):
        self._login()
        response = self.client.get(self._url("nohistory"), {"start": "2026-01-01", "end": "2026-01-02"})
        self.assertEqual(response.status_code, 404)

    def test_unknown_station_returns_404(self):
        self._login()
        response = self.client.get(self._url("doesnotexist"), {"start": "2026-01-01", "end": "2026-01-02"})
        self.assertEqual(response.status_code, 404)

    @patch("pyobs_weather.api.views.read_sensor_values")
    def test_authenticated_user_gets_formatted_csv_with_blanks_for_missing_data(self, mock_read):
        # only "temp" has any data -- "humid" (the other sensor _TestStationHandler creates)
        # should still get a column, just with blank cells, not be dropped or error
        def fake_read(sensor, start, end, agg_type="mean"):
            if sensor.type.code != "temp":
                return []
            return [{"time": "2026-01-01T00:00:00Z", "value": {"mean": 12.3456, "min": 12.0, "max": 12.5}[agg_type]}]

        mock_read.side_effect = fake_read
        self._login()

        response = self.client.get(self._url("teststation"), {"start": "2026-01-01", "end": "2026-01-02"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn('attachment; filename="teststation_2026-01-01_2026-01-02.csv"', response["Content-Disposition"])

        content = b"".join(response.streaming_content).decode()
        rows = [line.split(",") for line in content.strip().split("\r\n")]
        header, data_row = rows[0], rows[1]

        self.assertEqual(len(rows), 2)  # header + one timestamp row
        self.assertEqual(data_row[0], "2026-01-01T00:00:00Z")
        self.assertEqual(data_row[header.index("temp_mean")], "12.35")  # formatted to 2 decimals
        self.assertEqual(data_row[header.index("humid_mean")], "")  # no data -> blank, not dropped

    @patch("pyobs_weather.api.views.read_sensor_values")
    def test_empty_range_returns_header_only(self, mock_read):
        mock_read.return_value = []
        self._login()

        response = self.client.get(self._url("teststation"), {"start": "2026-01-01", "end": "2026-01-02"})

        self.assertEqual(response.status_code, 200)
        content = b"".join(response.streaming_content).decode()
        rows = content.strip().split("\r\n")
        self.assertEqual(len(rows), 1)  # header row only, no crash
        self.assertEqual(rows[0].split(",")[0], "timestamp")

    def test_unparseable_date_returns_400(self):
        self._login()
        response = self.client.get(self._url("teststation"), {"start": "not-a-date", "end": "2026-01-02"})
        self.assertEqual(response.status_code, 400)

    def test_end_before_start_returns_400(self):
        self._login()
        response = self.client.get(self._url("teststation"), {"start": "2026-01-05", "end": "2026-01-01"})
        self.assertEqual(response.status_code, 400)

    @patch("pyobs_weather.api.views.read_sensor_values")
    def test_end_equal_start_is_a_valid_single_day_range(self, mock_read):
        # a bare end date is exclusive at the Influx layer, so start == end must still yield a
        # full day's range rather than being rejected as an empty/inverted one
        mock_read.return_value = []
        self._login()
        response = self.client.get(self._url("teststation"), {"start": "2026-01-01", "end": "2026-01-01"})
        self.assertEqual(response.status_code, 200)

    @patch("pyobs_weather.api.views.read_sensor_values")
    def test_bare_end_date_is_treated_as_inclusive(self, mock_read):
        # data timestamped exactly at the end date's midnight must be included -- InfluxDB's
        # range() stop is exclusive, so this only passes if the view bumps a bare end date by a day
        def fake_read(sensor, start, end, agg_type="mean"):
            if sensor.type.code != "temp" or agg_type != "mean":
                return []
            return [{"time": "2026-01-02T00:00:00Z", "value": 5.0}]

        mock_read.side_effect = fake_read
        self._login()

        response = self.client.get(self._url("teststation"), {"start": "2026-01-01", "end": "2026-01-02"})

        content = b"".join(response.streaming_content).decode()
        self.assertIn("2026-01-02T00:00:00Z", content)

    @patch("pyobs_weather.api.views.read_sensor_values")
    def test_timezone_aware_input_is_normalized_to_utc(self, mock_read):
        seen_ranges = []

        def fake_read(sensor, start, end, agg_type="mean"):
            seen_ranges.append((start, end))
            return []

        mock_read.side_effect = fake_read
        self._login()

        # 2026-01-01T00:00:00+02:00 == 2025-12-31T22:00:00Z
        response = self.client.get(
            self._url("teststation"), {"start": "2026-01-01T00:00:00+02:00", "end": "2026-01-02"}
        )

        self.assertEqual(response.status_code, 200)
        start_seen = seen_ranges[0][0]
        self.assertIsNone(start_seen.tzinfo)
        self.assertEqual(start_seen.hour, 22)
        self.assertEqual(start_seen.day, 31)


@override_settings(USE_INFLUX=False, ALLSKY_CACHE_SECONDS=60)
class AllskyViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.station = Station.objects.create(
            code="allskystation",
            name="Allsky Station",
            class_name="pyobs_weather.api.tests._TestStationHandler",
        )
        cls.sensor = Sensor.objects.get(station=cls.station, type__code="humid")
        cls.camera = AllskyCamera.objects.create(
            code="cam1",
            name="Camera 1",
            link_url="http://camera.example/",
            description="On the roof",
            sensor=cls.sensor,
        )
        # created out of order: the list follows ``order``
        cls.cloudmap = AllskyImage.objects.create(
            camera=cls.camera, name="Cloud map", url="http://camera.example/cloudmap.png", order=2
        )
        cls.image = AllskyImage.objects.create(
            camera=cls.camera, name="Camera image", url="http://camera.example/latest.jpg", order=1
        )
        cls.off = AllskyCamera.objects.create(code="off", name="Off", active=False)
        cls.off_image = AllskyImage.objects.create(camera=cls.off, name="x", url="http://off.example/x.jpg")

    def setUp(self):
        cache.clear()

    @staticmethod
    def _response(content=b"jpegdata", content_type="image/jpeg", headers=None):
        res = Mock(content=content, headers={"Content-Type": content_type, **(headers or {})})
        res.raise_for_status = Mock()
        return res

    def _get(self, code, image_id, query=""):
        return self.client.get(reverse("allsky_image", args=[code, image_id]) + query)

    def test_config_says_whether_cameras_are_configured(self):
        self.assertTrue(json.loads(self.client.get(reverse("config")).content)["allsky_enabled"])
        AllskyCamera.objects.update(active=False)
        self.assertFalse(json.loads(self.client.get(reverse("config")).content)["allsky_enabled"])

    @patch("pyobs_weather.api.allsky.requests.get", side_effect=requests.ConnectionError("down"))
    def test_list_shows_active_cameras_with_images_and_sensor(self, mock_get):
        Value.objects.create(sensor=self.sensor, time=datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc), value=42.0)

        data = json.loads(self.client.get(reverse("allsky_list")).content)

        self.assertEqual(data["refresh_seconds"], 60)
        self.assertEqual([c["code"] for c in data["cameras"]], ["cam1"])
        cam = data["cameras"][0]
        self.assertEqual(cam["link"], "http://camera.example/")
        self.assertEqual(
            cam["images"],
            [{"id": self.image.id, "name": "Camera image"}, {"id": self.cloudmap.id, "name": "Cloud map"}],
        )
        self.assertEqual(cam["sensor"]["code"], "humid")
        self.assertEqual(cam["sensor"]["station"], "allskystation")
        self.assertEqual(cam["sensor"]["latest"], {"time": "2026-11-13T12:00:00Z", "value": 42.0})

    @patch("pyobs_weather.api.allsky.requests.get", side_effect=requests.ConnectionError("down"))
    def test_list_without_sensor_images_or_value(self, mock_get):
        AllskyCamera.objects.create(code="bare", name="Bare", order=5)
        cams = {c["code"]: c for c in json.loads(self.client.get(reverse("allsky_list")).content)["cameras"]}
        self.assertIsNone(cams["bare"]["sensor"])
        self.assertEqual(cams["bare"]["images"], [])
        self.assertIsNone(cams["bare"]["link"])
        self.assertIsNone(cams["cam1"]["sensor"]["latest"])

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_image_is_proxied_and_cached(self, mock_get):
        mock_get.return_value = self._response()

        first = self._get("cam1", self.image.id)
        second = self._get("cam1", self.image.id)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first["Content-Type"], "image/jpeg")
        self.assertEqual(first.content, b"jpegdata")
        self.assertEqual(second.content, b"jpegdata")
        mock_get.assert_called_once_with("http://camera.example/latest.jpg", timeout=10)

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_each_image_uses_its_own_url(self, mock_get):
        mock_get.return_value = self._response(b"png", "image/png")
        response = self._get("cam1", self.cloudmap.id)
        self.assertEqual(response["Content-Type"], "image/png")
        mock_get.assert_called_once_with("http://camera.example/cloudmap.png", timeout=10)

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_placeholder_header_is_passed_on(self, mock_get):
        mock_get.return_value = self._response(b"png", "image/png", {"X-Placeholder": "Daytime analysis is off"})
        self.assertEqual(self._get("cam1", self.cloudmap.id)["X-Placeholder"], "Daytime analysis is off")

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_list_has_the_time_of_the_newest_image(self, mock_get):
        mock_get.side_effect = lambda url, timeout: self._response(
            headers={
                "Last-Modified": "Fri, 13 Nov 2026 11:58:00 GMT" if "latest" in url else "Fri, 13 Nov 2026 11:59:30 GMT"
            }
        )
        cam = json.loads(self.client.get(reverse("allsky_list")).content)["cameras"][0]
        self.assertEqual(cam["last_image"], "2026-11-13T11:59:30Z")
        # the images were cached on the way: the browser's requests don't reach the camera again
        response = self._get("cam1", self.cloudmap.id)
        self.assertEqual(response["Last-Modified"], "Fri, 13 Nov 2026 11:59:30 GMT")
        self.assertEqual(mock_get.call_count, 2)

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_list_without_image_times(self, mock_get):
        mock_get.return_value = self._response()  # no Last-Modified
        self.assertIsNone(json.loads(self.client.get(reverse("allsky_list")).content)["cameras"][0]["last_image"])
        mock_get.side_effect = requests.ConnectionError("down")
        cache.clear()
        self.assertIsNone(json.loads(self.client.get(reverse("allsky_list")).content)["cameras"][0]["last_image"])

    def test_unknown_inactive_or_foreign_image_is_404(self):
        for code, image_id in [
            ("nope", self.image.id),
            ("cam1", 99999),
            ("off", self.off_image.id),
            ("cam1", self.off_image.id),
        ]:
            self.assertEqual(self._get(code, image_id).status_code, 404)

    @patch("pyobs_weather.api.allsky.requests.get", side_effect=requests.ConnectionError("down"))
    def test_unreachable_camera_without_earlier_image_is_502(self, mock_get):
        self.assertEqual(self._get("cam1", self.image.id).status_code, 502)

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_unreachable_camera_serves_the_last_good_image(self, mock_get):
        mock_get.return_value = self._response(b"old")
        self._get("cam1", self.image.id)
        mock_get.side_effect = requests.ConnectionError("down")

        with override_settings(ALLSKY_CACHE_SECONDS=0):
            response = self._get("cam1", self.image.id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"old")
        self.assertIn("down", response["X-Fetch-Error"])

    @patch("pyobs_weather.api.allsky.requests.get")
    def test_query_string_cannot_change_the_url(self, mock_get):
        mock_get.return_value = self._response()
        self._get("cam1", self.image.id, "?url=http://evil.example/")
        mock_get.assert_called_once_with("http://camera.example/latest.jpg", timeout=10)


class ForecastViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # created out of order: the list follows ``order``
        cls.sat = ForecastEmbed.objects.create(
            name="Satellite", url="https://embed.example/sat", height=600, description="(c) Example", order=2
        )
        cls.map = ForecastEmbed.objects.create(
            name="Cloud map", url="https://embed.example/map", link_url="https://example.com/map", order=1
        )
        cls.off = ForecastEmbed.objects.create(name="Off", url="https://embed.example/off", active=False)

    def test_config_says_whether_embeds_are_configured(self):
        self.assertTrue(json.loads(self.client.get(reverse("config")).content)["forecast_enabled"])
        ForecastEmbed.objects.update(active=False)
        self.assertFalse(json.loads(self.client.get(reverse("config")).content)["forecast_enabled"])

    def test_list_shows_active_embeds_in_order(self):
        data = json.loads(self.client.get(reverse("forecast_list")).content)
        self.assertEqual([e["name"] for e in data["embeds"]], ["Cloud map", "Satellite"])
        cloud, sat = data["embeds"]
        self.assertEqual(cloud["link"], "https://example.com/map")
        self.assertEqual(cloud["height"], 380)
        self.assertFalse(cloud["full_width"])
        # without link_url the "open" link is the embed itself
        self.assertEqual(sat["link"], "https://embed.example/sat")
        self.assertEqual(sat["height"], 600)
        self.assertEqual(sat["description"], "(c) Example")

    def test_url_must_be_https_and_height_in_range(self):
        for kwargs in ({"url": "http://embed.example/x"}, {"url": "https://embed.example/x", "height": 50}):
            embed = ForecastEmbed(name="Bad", **kwargs)
            with self.assertRaises(ValidationError):
                embed.full_clean()
        ForecastEmbed(name="Good", url="https://embed.example/x").full_clean()


class ConfigVersionTests(TestCase):
    def test_version_names_the_rotse_release(self):
        # ROTSE fork: the UI shows upstream version + our release, so it is clear this is not upstream pyobs-weather
        from pyobs_weather.fork import FORK_RELEASE
        from pyobs_weather.version import VERSION

        version = json.loads(self.client.get(reverse("config")).content)["version"]
        self.assertEqual(version, f"{VERSION}-{FORK_RELEASE}")
        self.assertRegex(FORK_RELEASE, r"^rotse\.[1-9][0-9]*$")
