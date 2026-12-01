import atexit
from typing import List, Tuple, Optional
from influxdb_client import InfluxDBClient, Point
from datetime import datetime
from influxdb_client.client.write_api import SYNCHRONOUS, WriteApi

from pyobs_weather.settings import (
    INFLUXDB_URL,
    INFLUXDB_ORG,
    INFLUXDB_TOKEN,
    INFLUXDB_BUCKET,
    INFLUXDB_BUCKET_5MIN,
)
from pyobs_weather.weather.models import Station, Sensor

_client: InfluxDBClient | None = None
_write_api: WriteApi | None = None


def get_client() -> InfluxDBClient:
    global _client, _write_api
    if _client is None:
        c = InfluxDBClient(url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG)
        _write_api = c.write_api(write_options=SYNCHRONOUS)
        atexit.register(c.close)
        _client = c
    return _client  # type: ignore[return-value]


def _get_write_api() -> WriteApi:
    get_client()
    assert _write_api is not None
    return _write_api


def read_sensor_value(sensor):
    client = get_client()
    query = f"""
        from(bucket:"{INFLUXDB_BUCKET}")
            |> range(start: -5m)\
            |> filter(fn:(r) => r._measurement == "{sensor.station.code}")
            |> filter(fn:(r) => r._field == "{sensor.type.code}")
            |> last()
        """
    result = client.query_api().query(org=INFLUXDB_ORG, query=query)
    value = result.to_values(columns=["_time", "_value"])

    return {"time": value[0][0], "value": value[0][1]} if len(value) > 0 else None


def read_sensor_values(sensor, start, end, agg_type: str = "mean", every_s: Optional[int] = None):
    """Read aggregated values. With every_s (seconds, > 60) the 1-minute aggregates are combined
    further into windows of that size (mean of means, min of mins, max of maxes), so long ranges
    stay a manageable number of points. [ROTSE patch]"""
    client = get_client()
    window = ""
    if every_s is not None and every_s > 60:
        fn = agg_type if agg_type in ("mean", "min", "max") else "mean"
        window = f"|> aggregateWindow(every: {int(every_s)}s, fn: {fn}, createEmpty: false, timeSrc: \"_start\")"
    query = f"""
        from(bucket:"{INFLUXDB_BUCKET_5MIN}")
            |> range(start: {start.strftime('%Y-%m-%dT%H:%M:%SZ')}, stop: {end.strftime('%Y-%m-%dT%H:%M:%SZ')})\
            |> filter(fn:(r) => r._measurement == "{sensor.station.code}")
            |> filter(fn:(r) => r.agg_type == "{agg_type}")
            |> filter(fn:(r) => r._field == "{sensor.type.code}")
            {window}
        """
    result = client.query_api().query(org=INFLUXDB_ORG, query=query)
    temp = result.to_values(columns=["_time", "_value"])

    values = []
    for value in temp:
        values.append({"time": value[0].strftime("%Y-%m-%dT%H:%M:%SZ"), "value": value[1]})

    return values


def write_sensor_value(sensor: Sensor, time: datetime, value: float, station: Optional[str] = None):
    """Write single value to influx.

    Args:
        sensor: Sensor to write value for.
        time: Time of sensor reading.
        value: Value of reading.
    """
    if station is None:
        station = sensor.station.code

    p = Point(station).field(sensor.type.code, value).time(time.strftime("%Y-%m-%dT%H:%M:%SZ"))
    _get_write_api().write(bucket=INFLUXDB_BUCKET, org=INFLUXDB_ORG, record=p)


def write_sensor_values(time: datetime, station: Station, values: List[Tuple[str, float]]) -> None:
    """Write a whole set of measurements to influx.

    Args:
        time: Time of measurements.
        station: Station to write for.
        values: List of [str, float] tuples with sensor readings.
    """
    p = Point(station.code)
    for sensor, value in values:
        p = p.field(sensor, value)
    p = p.time(time.strftime("%Y-%m-%dT%H:%M:%SZ"))
    _get_write_api().write(bucket=INFLUXDB_BUCKET, org=INFLUXDB_ORG, record=p)