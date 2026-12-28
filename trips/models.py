from django.db import models


class Place(models.Model):
    """A US city, used to locate stations and trip endpoints without a network call."""

    key = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    name = models.CharField(max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["state", "key"], name="place_state_key_uniq")
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.state}"


class FuelStation(models.Model):
    """A truck stop with its price per gallon, located at the centre of its city."""

    opis_id = models.PositiveIntegerField(primary_key=True)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    price = models.DecimalField(max_digits=11, decimal_places=8)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0), name="fuel_station_price_positive"
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.city}, {self.state})"
