"""Build data/us_places.csv, the offline gazetteer, from the GeoNames US dump.

Only needed to regenerate the committed file:

    curl -O https://download.geonames.org/export/dump/US.zip
    uv run python -m scripts.build_places US.zip fuel-prices.csv
"""

import csv
import io
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from trips.places import US_STATES, place_key

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "us_places.csv"
HISTORICAL = {"PPLH", "PPLQ", "PPLW"}
TOWNSHIPS = {"ADM3", "ADM4"}
# Names the price list or everyday usage spells differently from GeoNames.
ALIASES = {
    ("New York", "NY"): "New York City",
    ("Bronx", "NY"): "The Bronx",
    ("S Coffeyville", "OK"): "South Coffeyville",
    ("Canon City", "CO"): "Cañon City",
    ("Hot Springs National Park", "AR"): "Hot Springs",
}


class Place(NamedTuple):
    population: int
    name: str
    state: str
    latitude: str
    longitude: str


def read_geonames(archive: Path) -> Iterator[tuple[bool, list[str], Place]]:
    """Yield (is a populated place, alternate names, place)."""
    with zipfile.ZipFile(archive) as dump, dump.open("US.txt") as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            row = line.split("\t")
            name, alternates, lat, lon = row[1], row[3], row[4], row[5]
            kind, feature, state = row[6], row[7], row[10]
            if state not in US_STATES or feature in HISTORICAL:
                continue
            if kind == "P" or feature in TOWNSHIPS:
                place = Place(int(row[14] or 0), name, state, lat, lon)
                yield kind == "P", alternates.split(","), place


def build(archive: Path, prices: Path) -> tuple[list[Place], list[tuple[str, str]]]:
    towns: dict[tuple[str, str], Place] = {}
    fallbacks: dict[tuple[str, str], Place] = {}

    def keep(index: dict[tuple[str, str], Place], name: str, place: Place) -> None:
        key = place_key(name), place.state
        if key not in index or place.population > index[key].population:
            index[key] = place

    for populated, alternates, place in read_geonames(archive):
        keep(towns if populated else fallbacks, place.name, place)
        for alternate in alternates:
            keep(fallbacks, alternate, place)

    with prices.open(encoding="utf-8-sig", newline="") as file:
        cities = {
            (" ".join(row["City"].split()), row["State"].strip())
            for row in csv.DictReader(file)
            if row["State"].strip() in US_STATES
        }

    chosen = {key: place for key, place in towns.items() if place.population > 0}
    missing = []
    for city, state in sorted(cities | ALIASES.keys()):
        key = place_key(city), state
        canonical = place_key(ALIASES.get((city, state), city)), state
        place = towns.get(canonical) or fallbacks.get(canonical)
        if place:
            chosen[key] = place if key in towns else place._replace(name=city)
        else:
            missing.append((city, state))
    return sorted(chosen.values(), key=lambda p: (p.state, p.name)), missing


def main() -> None:
    places, missing = build(Path(sys.argv[1]), Path(sys.argv[2]))
    with OUTPUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["name", "state", "latitude", "longitude"])
        writer.writerows(place[1:] for place in places)
    print(f"{len(places)} places written, {len(missing)} cities unresolved: {missing}")


if __name__ == "__main__":
    main()
