"""Adapters for the free map services: OSRM for routes, Nominatim for addresses.

Answers are cached, so a repeated trip makes no external call.
"""

import hashlib
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import httpx
from django.conf import settings
from django.core.cache import cache

from trips.errors import LocationNotFound, MapServiceUnavailable, NoRoute
from trips.geometry import Point, sample_line

METERS_PER_MILE = 1609.344
CACHE_SECONDS = 7 * 24 * 60 * 60
# Both public services allow at most one request per second.
SECONDS_BETWEEN_CALLS = 1.0

_client = httpx.Client(
    timeout=httpx.Timeout(15, connect=5), headers={"User-Agent": "django-fuel-route-planner/1.0"}
)
_throttle = threading.Lock()
_next_call: dict[str, float] = defaultdict(float)


@dataclass(frozen=True, slots=True)
class Route:
    miles: float
    seconds: float
    line: list[Point]  # evenly spaced, see geometry.sample_line


def find_address(text: str) -> Point:
    """Locate a free-form US address (or 'lat,lon') with one Nominatim call."""
    key = _cache_key("address", " ".join(text.lower().split()))
    if (point := cache.get(key)) is None:
        response = _get(
            settings.GEOCODING_URL,
            "/search",
            {"q": text, "format": "jsonv2", "limit": 1, "addressdetails": 1},
        )
        results = _json(response)
        # Checked here, not with countrycodes=us: that filter turns "Toronto, ON" into a US village.
        if not results or results[0].get("address", {}).get("country_code") != "us":
            raise LocationNotFound(f"Could not find '{text}' in the USA.")
        point = Point(float(results[0]["lat"]), float(results[0]["lon"]))
        cache.set(key, point, CACHE_SECONDS)
    return point


def find_route(start: Point, finish: Point) -> Route:
    """Get the driving route with one OSRM call."""
    stops = ";".join(f"{p.longitude:.5f},{p.latitude:.5f}" for p in (start, finish))
    key = _cache_key("route", stops)
    if (route := cache.get(key)) is None:
        response = _get(
            settings.ROUTING_URL,
            f"/route/v1/driving/{stops}",
            {"overview": "full", "geometries": "geojson"},
            accept=(200, 400),
        )
        body = _json(response)
        if body.get("code") in {"NoRoute", "NoSegment"}:
            raise NoRoute("There is no driving route between these locations.")
        if body.get("code") != "Ok":
            raise MapServiceUnavailable("The routing service rejected the request.")
        found = body["routes"][0]
        line = [Point(lat, lon) for lon, lat in found["geometry"]["coordinates"]]
        route = Route(found["distance"] / METERS_PER_MILE, found["duration"], sample_line(line))
        cache.set(key, route, CACHE_SECONDS)
    return route


def _get(
    base_url: str, path: str, params: dict[str, Any], accept: tuple[int, ...] = (200,)
) -> httpx.Response:
    with _throttle:
        now = time.monotonic()
        wait = max(0.0, _next_call[base_url] - now)
        _next_call[base_url] = now + wait + SECONDS_BETWEEN_CALLS
    time.sleep(wait)
    try:
        response = _client.get(base_url + path, params=params)
    except httpx.HTTPError as error:
        raise MapServiceUnavailable("The map service did not respond.") from error
    if response.status_code not in accept:
        raise MapServiceUnavailable(f"The map service answered {response.status_code}.")
    return response


def _json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError as error:
        raise MapServiceUnavailable("The map service sent an invalid answer.") from error


def _cache_key(kind: str, value: str) -> str:
    return f"{kind}:{hashlib.sha256(value.encode()).hexdigest()}"
