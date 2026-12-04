
import math

from rest_framework import serializers


class RouteOptimizationSerializer(serializers.Serializer):

    start = serializers.CharField(
        required=True,
        max_length=255,
        min_length=2,
        trim_whitespace=True
    )

    finish = serializers.CharField(
        required=True,
        max_length=255,
        min_length=2,
        trim_whitespace=True
    )

    initial_fuel_gallons = serializers.FloatField(
        required=False,
        default=50.0,
        min_value=0.0,
        max_value=50.0
    )

    location_mode = serializers.ChoiceField(
        choices=["estimated", "station_only"],
        required=False,
        default="estimated"
    )

    def validate_initial_fuel_gallons(self, value):

        if not math.isfinite(value):
            raise serializers.ValidationError(
                "Initial fuel must be a finite number."
            )

        return value

    def validate(self, data):

        start = " ".join(data["start"].split())
        finish = " ".join(data["finish"].split())

        if start.casefold() == finish.casefold():
            raise serializers.ValidationError(
                "Start and finish locations must be different."
            )

        data["start"] = start
        data["finish"] = finish

        return data
