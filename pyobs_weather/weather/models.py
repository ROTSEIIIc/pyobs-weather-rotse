import json
import logging
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django_celery_beat.models import CrontabSchedule, IntervalSchedule, PeriodicTask

from pyobs_weather.weather.utils import get_class
from pyobs_weather.settings import USE_INFLUX

log = logging.getLogger(__name__)


class Evaluator(models.Model):
    """A sensor evaluator."""

    id = models.AutoField(primary_key=True)
    name = models.CharField("Name of evaluator", max_length=15, unique=True)
    class_name = models.CharField("Python class to call", max_length=50)
    kwargs = models.CharField(
        "JSON encoded kwargs to pass to constructor",
        max_length=50,
        blank=True,
        null=True,
    )

    def __str__(self):
        params = ["%s=%s" % (k, str(v)) for k, v in json.loads(self.kwargs).items()] if self.kwargs else ""
        return self.name + ": " + self.class_name + "(" + ", ".join(params) + ")"


class Station(models.Model):
    """A weather station."""

    id = models.AutoField(primary_key=True)
    code = models.CharField("Code for weather station", max_length=20, unique=True)
    name = models.CharField("Name of weather station", max_length=50)
    class_name = models.CharField("Name of Python class to handle station", max_length=100)
    kwargs = models.TextField("JSON encoded kwargs used when instantiating Python class", default="{}")
    crontab = models.ForeignKey(CrontabSchedule, on_delete=models.CASCADE, blank=True, null=True)
    interval = models.ForeignKey(IntervalSchedule, on_delete=models.CASCADE, blank=True, null=True)
    weight = models.FloatField("Weight for station in global average", default=1)
    history = models.BooleanField("Whether to keep more than one point", default=True)
    active = models.BooleanField("Whether station is currently active", default=True)
    color = models.CharField("Plot color", max_length=20, default="rgba(0, 0, 0, 0.1)")

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # actually save model
        models.Model.save(self, *args, **kwargs)

        # create sensors for station
        kls = get_class(self.class_name)
        obj = kls(**json.loads(self.kwargs), station=self)
        obj.create_sensors()

        # if exists, delete old schedule
        try:
            # get current database object
            old = Station.objects.get(id=self.id)

            # find PeriodicTask and delete it
            try:
                PeriodicTask.objects.filter(name=old.name).delete()
            except PeriodicTask.DoesNotExist:
                pass

        except Station.DoesNotExist:
            pass

        # update periodic task
        if self.crontab is not None or self.interval is not None:
            PeriodicTask.objects.get_or_create(
                crontab=self.crontab,
                interval=self.interval,
                name=self.name,
                task="pyobs_weather.weather.tasks.update_stations",
                args='["%s"]' % self.code,
            )

    def delete(self, *args, **kwargs):
        # delete period task
        PeriodicTask.objects.filter(name=self.name).delete()

        # delete myself
        models.Model.delete(self, *args, **kwargs)


class SensorType(models.Model):
    """A sensor type."""

    id = models.AutoField(primary_key=True)
    code = models.CharField("Code for sensor type", max_length=10, unique=True)
    name = models.CharField("Name of sensor type", max_length=50)
    unit = models.CharField("Unit for value", max_length=10)
    average = models.BooleanField("Calculate average for this type", default=True)

    def __str__(self):
        return "%s (%s)" % (self.name, self.code)


class Sensor(models.Model):
    """A sensor."""

    id = models.AutoField(primary_key=True)
    station = models.ForeignKey(Station, on_delete=models.CASCADE, db_index=True)
    type = models.ForeignKey(SensorType, on_delete=models.CASCADE)
    evaluators = models.ManyToManyField(Evaluator, blank=True)
    good = models.BooleanField("Whether its current value was evaluated as good", blank=True, null=True)
    since = models.DateTimeField("Time the good parameter last changed", blank=True, null=True)
    delay_good = models.IntegerField("Delay in seconds before switching to good weather", default=0)
    delay_bad = models.IntegerField("Delay in seconds before switching to bad weather", default=0)
    bad_since = models.DateTimeField("Time of last bad sensor value", blank=True, null=True)
    good_since = models.DateTimeField("Time of last good sensor value", blank=True, null=True)
    average = models.BooleanField("Whether to use this in average", default=True)
    active = models.BooleanField("Whether to use this sensor", default=True)

    def __str__(self):
        return self.station.name + ": " + self.type.name

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["station", "type"], name="unique_sensor_station_type"),
        ]


class Value(models.Model):
    """A single value from a sensor."""

    id = models.AutoField(primary_key=True)
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, db_index=True)
    time = models.DateTimeField("Date and time when value was measured", db_index=True)
    value = models.FloatField("Measured value", null=True, blank=True)

    def save(self, *args, **kwargs):
        # actually save model
        models.Model.save(self, *args, **kwargs)

        # if station doesn't want to keep history, delete old
        if not self.sensor.station.history and not USE_INFLUX:
            Value.objects.filter(time__lt=self.time, sensor=self.sensor).delete()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sensor", "time"], name="unique_value_sensor_time"),
        ]


class GoodWeather(models.Model):
    """Times of changes from good to bad weather and vice versa."""

    id = models.AutoField(primary_key=True)
    time = models.DateTimeField("Date and time of status change", db_index=True, auto_now_add=True)
    good = models.BooleanField("Weather now good?")


class AllskyCamera(models.Model):
    """An allsky camera shown on the Allsky page with its images (see :class:`AllskyImage`).

    The server fetches the images (they need not be reachable from the browser) and keeps only the latest of each
    for a short time; the camera software keeps its own history.
    """

    id = models.AutoField(primary_key=True)
    code = models.SlugField("Code for camera", max_length=20, unique=True)
    name = models.CharField("Name of camera", max_length=50)
    link_url = models.URLField("URL of the camera's own web page (optional)", max_length=500, blank=True)
    description = models.TextField("Text shown below the images (optional)", blank=True)
    sensor = models.ForeignKey(
        Sensor,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        help_text="Sensor whose latest value is shown with the images, e.g. a cloud cover (optional)",
    )
    order = models.IntegerField("Position on the page (ascending)", default=0)
    active = models.BooleanField("Whether the camera is shown", default=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class AllskyImage(models.Model):
    """One image of an allsky camera, e.g. the latest camera image, a north-up view or a cloud map."""

    id = models.AutoField(primary_key=True)
    camera = models.ForeignKey(AllskyCamera, on_delete=models.CASCADE, related_name="images")
    name = models.CharField("Name shown above the image", max_length=50)
    url = models.URLField("URL of the latest image (JPEG or PNG)", max_length=500)
    order = models.IntegerField("Position among the camera's images (ascending)", default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.camera.name}: {self.name}"


def validate_https(value):
    """Embedded pages must be https: browsers block http frames in https pages and they would leak the page."""
    if not value.lower().startswith("https://"):
        raise ValidationError("Use an https:// URL.")


class ForecastEmbed(models.Model):
    """An external page (forecast map, satellite loop, widget) embedded as an iframe on the Forecast page.

    The browser loads it straight from the provider; the server never fetches it. Use the provider's official embed
    or widget URL: most normal pages refuse to be framed.
    """

    id = models.AutoField(primary_key=True)
    name = models.CharField("Title shown above the embed", max_length=50)
    url = models.URLField("URL of the embed or widget (https)", max_length=1000, validators=[validate_https])
    link_url = models.URLField(
        "URL opened by the 'open' link (optional; default: the embed URL)", max_length=1000, blank=True
    )
    height = models.PositiveIntegerField(
        "Height of the embed in pixels",
        default=380,
        validators=[MinValueValidator(150), MaxValueValidator(2000)],
    )
    full_width = models.BooleanField(
        "Use the full page width (otherwise two embeds share a row on wide screens)", default=False
    )
    description = models.TextField("Text shown below the embed, e.g. the provider's attribution (optional)", blank=True)
    order = models.IntegerField("Position on the page (ascending)", default=0)
    active = models.BooleanField("Whether the embed is shown", default=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name
