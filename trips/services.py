"""The use case: plan a trip and its cheapest fuel stops."""

from dataclasses import dataclass
from decimal import Decimal

from trips.fuel import Offer, Purchase, plan_purchases
from trips.geometry import Point, match_to_route
from trips.maps import Route, find_address, find_route
from trips.models import FuelStation, Place
from trips.places import parse_city_state, place_key

# Stations are located by city, so the corridor has to allow for the distance
# between a city's centre and its highway exit.
CORRIDOR_MILES = 10.0


@dataclass(frozen=True, slots=True)
class FuelStop:
    station: FuelStation
    purchase: Purchase
    miles_off_route: float


@dataclass(frozen=True, slots=True)
class Trip:
    start: Point
    finish: Point
    route: Route
    stops: list[FuelStop]

    @property
    def total_cost(self) -> Decimal:
        return sum((stop.purchase.cost for stop in self.stops), Decimal("0.00"))

    @property
    def total_gallons(self) -> Decimal:
        return sum((stop.purchase.gallons for stop in self.stops), Decimal("0.000"))


def plan_trip(start: str, finish: str) -> Trip:
    start_point, finish_point = locate(start), locate(finish)
    route = find_route(start_point, finish_point)

    matches = stations_along(route)
    purchases = plan_purchases([offer for offer, _ in matches.values()], route.miles)
    stations = FuelStation.objects.in_bulk([p.offer.station_id for p in purchases])
    stops = [
        FuelStop(stations[p.offer.station_id], p, matches[p.offer.station_id][1]) for p in purchases
    ]
    return Trip(start_point, finish_point, route, stops)


def locate(text: str) -> Point:
    """Resolve 'City, State' from the local gazetteer; anything else costs one API call."""
    if city_state := parse_city_state(text):
        city, state = city_state
        place = Place.objects.filter(state=state, key=place_key(city)).first()
        if place:
            return Point(place.latitude, place.longitude)
    return find_address(text)


def stations_along(route: Route) -> dict[int, tuple[Offer, float]]:
    """The offer and the miles off route of every station in the corridor, by station id."""
    latitudes = [point.latitude for point in route.line]
    longitudes = [point.longitude for point in route.line]
    margin = 0.5  # degrees; wider than the corridor anywhere in the USA
    rows = list(
        FuelStation.objects.filter(
            latitude__range=(min(latitudes) - margin, max(latitudes) + margin),
            longitude__range=(min(longitudes) - margin, max(longitudes) + margin),
        ).values_list("opis_id", "price", "latitude", "longitude")
    )
    points = (Point(latitude, longitude) for _, _, latitude, longitude in rows)
    matches = match_to_route(route.line, route.miles, points, CORRIDOR_MILES)
    return {
        opis_id: (Offer(opis_id, match.mile, price), match.miles_off_route)
        for (opis_id, price, _, _), match in zip(rows, matches, strict=True)
        if match
    }
