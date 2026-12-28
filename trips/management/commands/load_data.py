import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median_low
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from trips.models import FuelStation, Place
from trips.places import US_STATES, place_key

PLACES_CSV = settings.BASE_DIR / "data" / "us_places.csv"


class Command(BaseCommand):
    help = "Replace the places and fuel stations with the contents of the CSV files."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("prices", type=Path, help="CSV with the fuel price list")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            places = read_places(PLACES_CSV)
            stations, unlocated = read_stations(options["prices"], places)
        except (OSError, KeyError, ValueError, InvalidOperation) as error:
            raise CommandError(f"Could not read the data: {error!r}") from error

        with transaction.atomic():
            Place.objects.all().delete()
            FuelStation.objects.all().delete()
            Place.objects.bulk_create(places.values(), batch_size=1000)
            FuelStation.objects.bulk_create(stations, batch_size=1000)
        self.stdout.write(f"Loaded {len(places)} places and {len(stations)} fuel stations.")
        if unlocated:
            self.stdout.write(f"Skipped, city not found: {', '.join(unlocated)}")


def read_places(path: Path) -> dict[tuple[str, str], Place]:
    places: dict[tuple[str, str], Place] = {}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = row["state"], place_key(row["name"])
            places[key] = Place(
                key=key[1],
                state=key[0],
                name=row["name"],
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
    return places


def read_stations(
    path: Path, places: dict[tuple[str, str], Place]
) -> tuple[list[FuelStation], list[str]]:
    """Read one station per OPIS id, US only.

    The list repeats some stations with different prices and no date. The median
    (always one of the listed prices) avoids promising the lowest or the highest.
    """
    rows_by_id: dict[int, list[dict[str, str]]] = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as file:
        for raw in csv.DictReader(file):
            row = {column: " ".join(value.split()) for column, value in raw.items()}
            if row["State"] in US_STATES:
                rows_by_id[int(row["OPIS Truckstop ID"])].append(row)

    stations, unlocated = [], []
    for opis_id, rows in rows_by_id.items():
        row = rows[0]
        place = places.get((row["State"], place_key(row["City"])))
        if place is None:
            unlocated.append(f"{row['Truckstop Name']} ({row['City']}, {row['State']})")
            continue
        stations.append(
            FuelStation(
                opis_id=opis_id,
                name=row["Truckstop Name"],
                address=row["Address"],
                city=row["City"],
                state=row["State"],
                price=median_low(Decimal(r["Retail Price"]) for r in rows),
                latitude=place.latitude,
                longitude=place.longitude,
            )
        )
    return stations, unlocated
