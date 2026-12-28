from decimal import Decimal

import pytest
from django.core.management import CommandError, call_command

from trips.models import FuelStation

HEADER = "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price\n"

pytestmark = pytest.mark.django_db


def load(tmp_path, rows: str) -> None:
    prices = tmp_path / "prices.csv"
    prices.write_text(HEADER + rows, encoding="utf-8")
    call_command("load_data", prices)


def test_keeps_one_us_station_per_id_at_its_median_price(tmp_path):
    load(
        tmp_path,
        "1,STOP,I-44,St. Louis   ,MO,1,3.10\n"
        "1,STOP,I-44,St. Louis,MO,1,3.90\n"
        "1,STOP,I-44,St. Louis,MO,1,3.20\n"
        "2,NORTH,HWY 401,Toronto,ON,1,2.00\n",
    )
    station = FuelStation.objects.get()
    assert (station.opis_id, station.city, station.price) == (1, "St. Louis", Decimal("3.20"))
    assert station.latitude == pytest.approx(38.6, abs=0.1)


def test_a_bad_file_keeps_the_previous_data(tmp_path):
    load(tmp_path, "1,STOP,I-44,St. Louis,MO,1,3.10\n")
    with pytest.raises(CommandError):
        load(tmp_path, "1,STOP,I-44,St. Louis,MO,1,cheap\n")
    assert FuelStation.objects.count() == 1
