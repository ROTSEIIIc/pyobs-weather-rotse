from django.urls import path

from pyobs_weather.api import allsky, forecast, views

urlpatterns = [
    path("config/", views.config, name="config"),
    path("allsky/", allsky.allsky_list, name="allsky_list"),
    path("allsky/<str:code>/images/<int:image_id>/", allsky.allsky_image, name="allsky_image"),
    path("forecast/", forecast.forecast_list, name="forecast_list"),
    path("me/", views.me, name="me"),
    path("current/", views.current, name="current"),
    path("stations/", views.stations_list, name="stations_list"),
    path("stations/<str:station_code>/", views.station_detail, name="station_detail"),
    path("stations/<str:station_code>/<str:sensor_code>/", views.sensor_detail, name="sensor_detail"),
    path("history/", views.history_types, name="history_types"),
    path("history/goodweather/", views.good_weather, name="good_weather"),
    path("history/export/<str:station_code>/", views.history_export, name="history_export"),
    path("history/<str:sensor_type>/", views.history, name="history"),
    path("sensors/", views.sensors, name="sensor_status"),
    path("timeline/", views.timeline, name="timeline"),
]
