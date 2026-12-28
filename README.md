# django-fuel

A Django API that plans a drive between two places in the USA and picks the cheapest places to
refuel, given a list of truck stop prices. It returns the route, the fuel stops, the total spent
on fuel and a link to an interactive map.

## Run it

Requires [uv](https://docs.astral.sh/uv/). No API keys are needed.

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py load_data path/to/fuel-prices-for-be-assessment.csv
uv run python manage.py runserver
```

The price list is not included in this repository.

## Use it

```
GET /api/route/?start=New York, NY&finish=Los Angeles, CA
```

`start` and `finish` accept `City, State`, a street address or `lat,lon`.

```jsonc
{
  "distance_miles": 2793.9,
  "total_fuel_cost_usd": "693.78",
  "total_gallons_purchased": "229.390",
  "fuel_stops": [
    {
      "station": "SHEETZ #639", "city": "Youngstown", "state": "OH",
      "route_mile": 390.6, "miles_off_route": 3.7,
      "price_per_gallon_usd": "3.0590", "gallons": "5.583", "cost_usd": "17.08"
      // also address, latitude, longitude
    }
    // 16 more
  ],
  "map_url": "http://localhost:8000/map/?start=...&finish=...",
  "route": { "type": "LineString", "coordinates": [[-74.00563, 40.71215]] }
  // also start, finish, duration_hours, vehicle
}
```

Open `map_url` in a browser to see the route and its stops.

To try it in Postman, import
[`django-fuel.postman_collection.json`](django-fuel.postman_collection.json). It covers valid trips and
errors, and expects the server at `http://127.0.0.1:8000` (change `base_url` otherwise).

| Status | Meaning |
|---|---|
| 400 | Missing input, or a location that is not in the USA |
| 422 | No driving route, or a stretch longer than 500 miles without a station |
| 503 | The map service failed |

## External calls and speed

| Request | External calls |
|---|---|
| Two `City, State` locations | 1 (route) |
| Each address or `lat,lon` | +1 (geocoding), so 3 at most |
| A repeated trip, for 7 days | 0 |

Measured once on a development laptop with `runserver`; the first request depends on the public
routing server.

| Trip | First request | Repeated |
|---|---|---|
| Chicago → Dallas (967 mi) | 1.3 s | 0.2 s |
| New York → Los Angeles (2,794 mi) | 3.2 s | 0.7 s |
| Seattle → Miami (3,324 mi) | 2.8 s | 0.7 s |

## How it works

| Module | Responsibility |
|---|---|
| `trips/views.py`, `serializers.py` | HTTP: input, output and error status |
| `trips/services.py` | The use case: locate, route, match stations, plan |
| `trips/fuel.py` | The optimiser. No Django, database or network |
| `trips/geometry.py` | Distance along the route and the station corridor. Also pure |
| `trips/maps.py` | OSRM and Nominatim clients, throttling and cache |
| `load_data` command | Loads the CSV files into SQLite ahead of time |

**Optimiser.** At each station, look at everything a full tank can reach. If something is cheaper,
buy just enough to get to the first such station. Otherwise fill up (or buy enough to finish) and
continue to the cheapest station in reach. The tests compare its cost with an independent dynamic
programming solver on 150 random trips.

## Assumptions and limits

- The vehicle leaves with a full tank. That fuel is not part of the total, so a trip of up to 500
  miles costs 0.
- Only the fuel price is minimised. Stopping has no cost, so some stops are small.
- The price list has no coordinates, so a station is placed at the centre of its city, and counts
  as on the route within 10 miles of it. The detour is not added to the distance or the cost.
- Canadian rows are ignored. Stations listed several times with different prices use the median.
- 6 of the 6,626 US stations are skipped because their city could not be located.
- OSRM routes for cars, not trucks. Its public server and Nominatim's are for light use: set
  `ROUTING_URL` and `GEOCODING_URL` to your own instances for production traffic.

## Checks

```bash
bash scripts/check.sh
```

Outside development set `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.

## Data sources

Routes and addresses: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, via
[OSRM](https://project-osrm.org) and [Nominatim](https://nominatim.org).
`data/us_places.csv` is derived from [GeoNames](https://www.geonames.org), CC BY 4.0.
