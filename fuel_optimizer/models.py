
from django.db import models


class FuelStation(models.Model):

    opis_id = models.PositiveIntegerField(db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    rack_id = models.PositiveIntegerField()

    retail_price = models.DecimalField(
        max_digits=12,
        decimal_places=8
    )

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    city_latitude = models.FloatField(
        null=True,
        blank=True
    )

    city_longitude = models.FloatField(
        null=True,
        blank=True
    )

    coordinate_source = models.CharField(
        max_length=50,
        default="unmatched"
    )

    location_accuracy = models.CharField(
        max_length=20,
        choices=[
            ("unknown", "Unknown"),
            ("city", "City Level"),
            ("station", "Station Level"),
        ],
        default="unknown"
    )

    class Meta:
        indexes = [
            models.Index(fields=["state", "city"]),
            models.Index(fields=["latitude", "longitude"]),
            models.Index(
                fields=["city_latitude", "city_longitude"]
            ),
        ]

    def __str__(self):
        return f"{self.name} - {self.city}, {self.state}"
