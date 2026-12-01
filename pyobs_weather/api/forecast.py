"""Forecast page: external pages (forecast maps, forecast widgets, satellite views) embedded as iframes.

Configured in the admin (:class:`~pyobs_weather.weather.models.ForecastEmbed`). Unlike the allsky images, the server
never fetches these: the browser loads each embed straight from its provider, so the viewer needs internet access
and the provider must allow being framed (official embed/widget URLs do).
"""

from django.http import JsonResponse

from pyobs_weather.weather.models import ForecastEmbed


def forecast_list(request):
    embeds = [
        {
            "id": embed.id,
            "name": embed.name,
            "url": embed.url,
            "link": embed.link_url or embed.url,
            "height": embed.height,
            "full_width": embed.full_width,
            "description": embed.description,
        }
        for embed in ForecastEmbed.objects.filter(active=True)
    ]
    return JsonResponse({"embeds": embeds})
