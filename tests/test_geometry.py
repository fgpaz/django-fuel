import itertools
import math

import pytest

from trips.geometry import SAMPLE_MILES, Point, match_to_route, sample_line, to_vector

# One degree of longitude on the equator is about 69.1 miles.
EQUATOR = [Point(0, 0), Point(0, 0.3), Point(0, 1)]


def test_samples_are_evenly_spaced_and_keep_both_ends():
    line = sample_line(EQUATOR)
    gaps = [math.dist(to_vector(a), to_vector(b)) for a, b in itertools.pairwise(line)]
    assert (line[0], line[-1]) == (EQUATOR[0], EQUATOR[-1])
    assert gaps == pytest.approx([SAMPLE_MILES] * len(gaps), rel=0.02)


def test_matches_points_inside_the_corridor_only():
    points = [Point(0.1, 0.5), Point(0.2, 0.5)]  # 6.9 and 13.8 miles off the route
    inside, outside = match_to_route(sample_line(EQUATOR), 80, points, corridor_miles=10)
    assert inside is not None
    assert inside.mile == pytest.approx(40, abs=0.5)  # scaled to the driving distance
    assert inside.miles_off_route == pytest.approx(6.9, abs=0.1)
    assert outside is None


def test_a_route_without_length_still_has_two_points():
    assert sample_line([Point(1, 1), Point(1, 1)]) == [Point(1, 1), Point(1, 1)]
