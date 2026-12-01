from django.contrib import admin

from pyobs_weather.weather.models import AllskyCamera, AllskyImage, Station, SensorType, Sensor, Evaluator

admin.site.register(Station)
admin.site.register(SensorType)
admin.site.register(Sensor)
admin.site.register(Evaluator)


class AllskyImageInline(admin.TabularInline):
    model = AllskyImage
    extra = 1


@admin.register(AllskyCamera)
class AllskyCameraAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "sensor", "order", "active")
    list_editable = ("order", "active")
    inlines = [AllskyImageInline]
