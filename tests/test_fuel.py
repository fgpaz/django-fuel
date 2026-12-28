import random
from decimal import Decimal

import pytest

from trips.errors import OutOfFuel
from trips.fuel import MILES_PER_GALLON, RANGE_MILES, Offer, plan_purchases


def offers(*pairs: tuple[float, str]) -> list[Offer]:
    return [Offer(i, mile, Decimal(price)) for i, (mile, price) in enumerate(pairs)]


def cheapest_cost(stations: list[Offer], trip_miles: int, step: int) -> Decimal:
    """Independent check: try every fuel level at every `step` miles (dynamic programming)."""
    full = int(RANGE_MILES) // step
    prices: dict[int, Decimal] = {}
    for offer in stations:
        position = int(offer.mile) // step
        prices[position] = min(offer.price, prices.get(position, offer.price))
    best: dict[int, Decimal] = {full: Decimal(0)}  # fuel level -> money spent
    for position in range(trip_miles // step):
        if price := prices.get(position):
            for level in range(1, full + 1):
                if level - 1 in best:
                    filled = best[level - 1] + price * step / MILES_PER_GALLON
                    best[level] = min(filled, best.get(level, filled))
        best = {level - 1: cost for level, cost in best.items() if level > 0}
    return min(best.values())


def test_a_trip_within_range_buys_nothing():
    assert plan_purchases(offers((100, "1.00")), 500) == []


def test_buys_only_what_is_needed_to_arrive():
    [purchase] = plan_purchases(offers((400, "3.00")), 700)
    assert (purchase.gallons, purchase.cost) == (Decimal("20.000"), Decimal("60.00"))


def test_buys_just_enough_to_reach_a_cheaper_station():
    plan = plan_purchases(offers((400, "4.00"), (600, "3.00")), 1000)
    assert [(p.offer.mile, p.gallons) for p in plan] == [(400, 10), (600, 40)]


def test_fills_up_before_a_more_expensive_stretch():
    plan = plan_purchases(offers((400, "3.00"), (850, "4.00")), 1200)
    assert [(p.offer.mile, p.gallons) for p in plan] == [(400, 40), (850, 30)]


@pytest.mark.parametrize("miles", [[], [501], [400, 901]])
def test_a_gap_longer_than_the_range_is_an_error(miles):
    with pytest.raises(OutOfFuel):
        plan_purchases(offers(*((mile, "3.00") for mile in miles)), 1500)


def test_matches_an_independent_solver_on_random_trips():
    rng = random.Random(7)
    solved = 0
    for _ in range(150):
        trip_miles = rng.randrange(600, 2500, 50)
        stations = offers(
            *(
                (rng.randrange(0, trip_miles, 50), f"{rng.randint(250, 450) / 100}")
                for _ in range(rng.randint(5, 25))
            )
        )
        try:
            plan = plan_purchases(stations, trip_miles)
        except OutOfFuel:
            with pytest.raises(ValueError):  # the solver runs out of reachable states too
                cheapest_cost(stations, trip_miles, step=50)
            continue
        solved += 1
        assert sum(p.cost for p in plan) == cheapest_cost(stations, trip_miles, step=50)
    assert solved > 75
