"""Pure fuel optimiser: where to stop and how much to buy to spend the least."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from trips.errors import OutOfFuel

RANGE_MILES = 500.0
MILES_PER_GALLON = 10


@dataclass(frozen=True, slots=True)
class Offer:
    """Fuel for sale at a given mile of the route."""

    station_id: int
    mile: float
    price: Decimal


@dataclass(frozen=True, slots=True)
class Purchase:
    offer: Offer
    gallons: Decimal
    cost: Decimal


def plan_purchases(offers: Sequence[Offer], trip_miles: float) -> list[Purchase]:
    """Return the cheapest purchases for a vehicle that departs with a full tank.

    At each station, look at everything a full tank can reach:
    - something cheaper (arriving counts as free): buy just enough to reach the first one;
    - nothing cheaper: fill up here and continue to the cheapest station in reach.
    """
    ahead = sorted((o for o in offers if 0 <= o.mile < trip_miles), key=lambda o: o.mile)
    purchases: list[Purchase] = []
    mile, fuel = 0.0, RANGE_MILES  # fuel is measured in miles left
    current: Offer | None = None
    target: Offer | None

    while True:
        ahead = [o for o in ahead if o is not current and o.mile >= mile]
        reachable = [o for o in ahead if o.mile - mile <= RANGE_MILES]
        cheaper = next((o for o in reachable if current and o.price < current.price), None)
        arrives = trip_miles - mile <= RANGE_MILES

        if cheaper:
            target, needed = cheaper, cheaper.mile - mile
        elif arrives:
            target, needed = None, trip_miles - mile
        elif reachable:
            target = min(reachable, key=lambda o: (o.price, -o.mile))
            needed = RANGE_MILES
        else:
            raise OutOfFuel(
                f"No fuel station within {RANGE_MILES:.0f} miles after mile {mile:.0f}."
            )

        if current and needed > fuel:
            purchases.append(_buy(current, needed - fuel))
            fuel = needed
        if target is None:
            return purchases
        fuel -= target.mile - mile
        mile, current = target.mile, target


def _buy(offer: Offer, miles: float) -> Purchase:
    gallons = round(Decimal(miles) / MILES_PER_GALLON, 3)
    return Purchase(offer, gallons, round(gallons * offer.price, 2))
