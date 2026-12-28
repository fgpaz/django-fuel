"""Pure geometry: sample a route by distance and find what lies close to it."""

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import pairwise
from typing import NamedTuple

EARTH_RADIUS_MILES = 3958.8
SAMPLE_MILES = 0.25


class Point(NamedTuple):
    latitude: float
    longitude: float


class Vector(NamedTuple):
    """A point on the globe in miles from its centre.

    Straight-line distances between vectors match ground distances at corridor
    scale, at any latitude, without trigonometry per comparison.
    """

    x: float
    y: float
    z: float


class Match(NamedTuple):
    mile: float
    miles_off_route: float


def to_vector(point: Point) -> Vector:
    lat, lon = math.radians(point.latitude), math.radians(point.longitude)
    ring = EARTH_RADIUS_MILES * math.cos(lat)
    return Vector(ring * math.cos(lon), ring * math.sin(lon), EARTH_RADIUS_MILES * math.sin(lat))


def sample_line(line: Sequence[Point]) -> list[Point]:
    """Resample a line into points evenly spaced by about SAMPLE_MILES, keeping both ends."""
    vectors = [to_vector(point) for point in line]
    lengths = [math.dist(a, b) for a, b in pairwise(vectors)]
    total = sum(lengths)
    if total == 0:
        return [line[0], line[-1]]
    step = total / math.ceil(total / SAMPLE_MILES)

    samples = [line[0]]
    travelled, target = 0.0, step
    for start, end, length in zip(line, line[1:], lengths, strict=False):
        while length and target <= travelled + length and target < total - step / 2:
            ratio = (target - travelled) / length
            samples.append(
                Point(
                    round(start.latitude + (end.latitude - start.latitude) * ratio, 5),
                    round(start.longitude + (end.longitude - start.longitude) * ratio, 5),
                )
            )
            target += step
        travelled += length
    samples.append(line[-1])
    return samples


def match_to_route(
    route: Sequence[Point], route_miles: float, points: Iterable[Point], corridor_miles: float
) -> list[Match | None]:
    """Give each point its closest route mile, or None when outside the corridor.

    `route` must be evenly spaced (see sample_line), so a sample's index is its mile.
    Samples are bucketed into corridor-sized cubes: only the 27 around a point can match.
    """

    def cell(vector: Vector) -> tuple[int, int, int]:
        x, y, z = (math.floor(axis / corridor_miles) for axis in vector)
        return x, y, z

    samples = [to_vector(point) for point in route]
    cells: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for index, sample in enumerate(samples):
        cells[cell(sample)].append(index)
    nearby: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    around = (-1, 0, 1)
    for (x, y, z), indexes in cells.items():
        for neighbour in ((x + i, y + j, z + k) for i in around for j in around for k in around):
            nearby[neighbour].extend(indexes)

    miles_per_step = route_miles / (len(samples) - 1)
    matches: list[Match | None] = []
    for point in points:
        vector = to_vector(point)
        candidates = nearby.get(cell(vector))
        best = min(((math.dist(vector, samples[i]), i) for i in candidates or ()), default=None)
        if best is None or best[0] > corridor_miles:
            matches.append(None)
        else:
            matches.append(Match(best[1] * miles_per_step, best[0]))
    return matches
