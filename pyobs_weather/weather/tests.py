from django.test import TestCase

# Create your tests here.


import json
from unittest import mock

from pyobs_weather.weather.evaluators.schmitt import SchmittTrigger
from pyobs_weather.weather.evaluators.switch import Switch
from pyobs_weather.weather.models import Sensor, SensorType, Station


class SwitchAreasTest(TestCase):
    """The danger area must cover the values the switch evaluates as bad."""

    def _bad_side(self, switch: Switch, area: dict) -> None:
        with mock.patch("pyobs_weather.weather.evaluators.switch.read_sensor_value") as read:
            for value in (-10.0, 10.0):
                read.return_value = {"value": value}
                inside = area.get("min", float("-inf")) <= value <= area.get("max", float("inf"))
                self.assertEqual(inside, not switch(None), f"value {value}")

    def test_not_inverted(self):
        s = Switch(threshold=0)
        self._bad_side(s, s.areas()[0])

    def test_inverted(self):
        s = Switch(threshold=0, invert=True)
        self._bad_side(s, s.areas()[0])

    def test_same_convention_as_schmitt(self):
        # SchmittTrigger with bad > good shades from bad upward, like a non-inverted Switch
        self.assertIn("min", SchmittTrigger(good=55, bad=60).areas()[0])
        self.assertIn("min", Switch(threshold=0).areas()[0])


class JSONCreateSensorsTest(TestCase):
    def _station(self, fields: dict) -> Station:
        # Station.save() instantiates the class and calls create_sensors(), as the admin does
        return Station.objects.create(
            code="j",
            name="J",
            class_name="pyobs_weather.weather.stations.JSON",
            kwargs=json.dumps({"url": "http://x/", "fields": fields}),
        )

    def test_code_only(self):
        # used to crash: a Sensor was passed where a SensorType was expected
        st = self._station({"t": {"code": "temp"}})
        self.assertEqual(Sensor.objects.get(station=st).type.code, "temp")

    def test_name_unit_differ_from_existing_type(self):
        # used to raise IntegrityError: code is unique, name/unit only matter for a new type
        SensorType.objects.create(code="dewpoint", name="Dew point", unit="°C")
        st = self._station({"d": {"code": "dewpoint", "name": "Dewpoint", "unit": "°"}})
        self.assertEqual(SensorType.objects.filter(code="dewpoint").count(), 1)
        self.assertEqual(Sensor.objects.get(station=st).type.unit, "°C")

    def test_new_custom_type(self):
        st = self._station({"c": {"code": "clouds", "name": "Cloud cover", "unit": "%"}})
        self.assertEqual(Sensor.objects.get(station=st).type.name, "Cloud cover")
