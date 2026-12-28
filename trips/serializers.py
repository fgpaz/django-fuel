from typing import Any
from urllib.parse import urlencode

from rest_framework import serializers

from trips.fuel import MILES_PER_GALLON, RANGE_MILES
from trips.geometry import Point
from trips.services import FuelStop, Trip


class TripQuery(serializers.Serializer[dict[str, str]]):
    start = serializers.CharField(max_length=200)
    finish = serializers.CharField(max_length=200)


def present_trip(trip: Trip, query: dict[str, str], map_url: str) -> dict[str, Any]:
    return {
        "start": {"query": query["start"], **trip.start._asdict()},
        "finish": {"query": query["finish"], **trip.finish._asdict()},
        "distance_miles": round(trip.route.miles, 1),
        "duration_hours": round(trip.route.seconds / 3600, 1),
        "vehicle": {"range_miles": RANGE_MILES, "miles_per_gallon": MILES_PER_GALLON},
        "total_fuel_cost_usd": str(trip.total_cost),
        "total_gallons_purchased": str(trip.total_gallons),
        "fuel_stops": [_present_stop(stop) for stop in trip.stops],
        "map_url": f"{map_url}?{urlencode(query)}",
        "route": {
            "type": "LineString",
            "coordinates": [[p.longitude, p.latitude] for p in trip.route.line],
        },
    }


def _present_stop(stop: FuelStop) -> dict[str, Any]:
    station, purchase = stop.station, stop.purchase
    return {
        "station": station.name,
        "address": station.address,
        "city": station.city,
        "state": station.state,
        **Point(station.latitude, station.longitude)._asdict(),
        "route_mile": round(purchase.offer.mile, 1),
        "miles_off_route": round(stop.miles_off_route, 1),
        "price_per_gallon_usd": str(round(station.price, 4)),
        "gallons": str(purchase.gallons),
        "cost_usd": str(purchase.cost),
    }
