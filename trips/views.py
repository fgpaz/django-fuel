from django.shortcuts import render
from django.urls import reverse
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from trips.errors import LocationNotFound, MapServiceUnavailable, NoRoute, OutOfFuel, TripError
from trips.serializers import TripQuery, present_trip
from trips.services import plan_trip

ERROR_STATUS: dict[type[TripError], int] = {
    LocationNotFound: status.HTTP_400_BAD_REQUEST,
    NoRoute: status.HTTP_422_UNPROCESSABLE_ENTITY,
    OutOfFuel: status.HTTP_422_UNPROCESSABLE_ENTITY,
    MapServiceUnavailable: status.HTTP_503_SERVICE_UNAVAILABLE,
}


class RouteView(APIView):
    """GET /api/route/?start=<location>&finish=<location>"""

    def get(self, request: Request) -> Response:
        query = TripQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        locations = query.validated_data
        try:
            trip = plan_trip(**locations)
        except TripError as error:
            return Response({"detail": str(error)}, status=ERROR_STATUS[type(error)])
        map_url = request.build_absolute_uri(reverse("map"))
        return Response(present_trip(trip, locations, map_url))


def map_page(request):
    """An interactive map that draws the answer of the route API."""
    return render(request, "trips/map.html")
