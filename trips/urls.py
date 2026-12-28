from django.urls import path

from trips.views import RouteView, map_page

urlpatterns = [
    path("api/route/", RouteView.as_view(), name="route"),
    path("map/", map_page, name="map"),
]
