import pytest

from trips.places import parse_city_state, place_key


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Dallas, TX", ("Dallas", "TX")),
        ("  new   york , new york, USA", ("new york", "NY")),
        ("Toronto, ON", None),
        ("Dallas", None),
        ("41.88,-87.63", None),
        ("350 5th Ave, New York, NY", None),
    ],
)
def test_parse_city_state(text, expected):
    assert parse_city_state(text) == expected


def test_spelling_variants_share_a_key():
    assert place_key("St. Louis") == place_key("Saint Louis")
    assert place_key("Cañon City") == place_key("Canon City")
