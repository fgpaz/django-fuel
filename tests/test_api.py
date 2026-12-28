from decimal import Decimal

import httpx
import pytest
from django.core.cache import cache

from trips import maps
from trips.models import FuelStation, Place

pytestmark = pytest.mark.django_db
METERS = 1609.344


class FakeMaps:
    """Stands in for OSRM and Nominatim, and records every call."""

    def __init__(self):
        self.calls: list[httpx.Request] = []
        self.route = httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": 700 * METERS,
                        "duration": 36000,
                        "geometry": {"coordinates": [[-100, 40], [-87, 40]]},
                    }
                ],
            },
        )
        self.country = "us"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        if request.url.path.startswith("/route/"):
            return self.route
        address = {"country_code": self.country}
        return httpx.Response(200, json=[{"lat": "40", "lon": "-87", "address": address}])


@pytest.fixture
def services(monkeypatch, settings):
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    cache.clear()
    fake = FakeMaps()
    monkeypatch.setattr(maps, "_client", httpx.Client(transport=httpx.MockTransport(fake)))
    monkeypatch.setattr(maps, "SECONDS_BETWEEN_CALLS", 0)
    return fake


@pytest.fixture(autouse=True)
def data():
    Place.objects.create(key="west", state="NE", name="West", latitude=40, longitude=-100)
    Place.objects.create(key="east", state="IN", name="East", latitude=40, longitude=-87)
    for opis_id, longitude, price in [(1, -93.5, "3.00"), (2, -93.4, "3.50")]:
        FuelStation.objects.create(
            opis_id=opis_id,
            name=f"STOP {opis_id}",
            address="I-80",
            city="Middle",
            state="IA",
            price=Decimal(price),
            latitude=40.05,
            longitude=longitude,
        )


def plan(client, start="West, NE", finish="East, IN"):
    return client.get("/api/route/", {"start": start, "finish": finish})


def test_returns_the_route_the_stops_and_the_total(client, services):
    body = plan(client).json()
    assert body["distance_miles"] == 700
    [stop] = body["fuel_stops"]
    assert (stop["station"], stop["gallons"], stop["cost_usd"]) == ("STOP 1", "20.000", "60.00")
    assert body["total_fuel_cost_usd"] == "60.00"
    assert body["route"]["coordinates"][0] == [-100, 40]
    assert client.get(body["map_url"]).status_code == 200


def test_cities_cost_one_external_call_and_repeats_cost_none(client, services):
    first, second = plan(client), plan(client)
    assert len(services.calls) == 1
    assert first.json() == second.json()


def test_two_addresses_cost_three_external_calls(client, services):
    assert plan(client, "1 First St, West, NE", "2 Second St, East, IN").status_code == 200
    assert len(services.calls) == 3


def test_query_count_does_not_grow_with_the_data(client, services, django_assert_num_queries):
    with django_assert_num_queries(4):  # two places, the corridor, the chosen stations
        plan(client)


def test_a_location_outside_the_usa_is_rejected(client, services):
    services.country = "ca"
    response = plan(client, start="Toronto, ON")
    assert response.status_code == 400
    assert "USA" in response.json()["detail"]


def test_missing_input_is_rejected_without_external_calls(client, services):
    response = client.get("/api/route/", {"start": "West, NE"})
    assert response.status_code == 400
    assert "finish" in response.json()
    assert services.calls == []


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (httpx.Response(400, json={"code": "NoRoute"}), 422),
        (httpx.Response(429), 503),
        (httpx.Response(200, text="<html>"), 503),
    ],
)
def test_routing_failures_are_reported_and_not_cached(client, services, answer, status):
    working, services.route = services.route, answer
    assert plan(client).status_code == status
    services.route = working
    assert plan(client).status_code == 200


def test_a_trip_without_stations_in_range_is_an_error(client, services):
    FuelStation.objects.all().delete()
    assert plan(client).status_code == 422
