
import math


class RouteValidationError(Exception):
    """Raised when a selected fuel route is infeasible."""
    pass


class ValidationService:

    VEHICLE_MPG = 10
    MAX_RANGE_MILES = 500
    TANK_CAPACITY = 50.0
    EPSILON = 1e-8

    def validate_and_recalculate(
        self,
        route,
        fuel_stops,
        initial_fuel_gallons=50.0
    ):

        segments = route["segments"]

        if len(segments) != len(fuel_stops) + 1:
            raise RouteValidationError(
                "Route segment count does not match fuel stops."
            )

        if not 0 <= initial_fuel_gallons <= self.TANK_CAPACITY:
            raise RouteValidationError(
                "Invalid initial fuel level."
            )

        distances = [
            segment["distance_miles"]
            for segment in segments
        ]

        for distance in distances:

            if not math.isfinite(distance) or distance < 0:
                raise RouteValidationError(
                    "Invalid segment distance."
                )

            if distance > self.MAX_RANGE_MILES:
                raise RouteValidationError(
                    "A route segment exceeds the 500-mile range."
                )

        current_fuel = float(initial_fuel_gallons)
        total_cost = 0.0
        total_purchased = 0.0
        cumulative_distance = 0.0

        updated_stops = []
        validated_segments = []

        for index, distance in enumerate(distances):

            fuel_needed = distance / self.VEHICLE_MPG
            departure_fuel = current_fuel

            if fuel_needed > current_fuel + self.EPSILON:
                raise RouteValidationError(
                    f"Insufficient fuel for segment {index + 1}."
                )

            current_fuel = max(
                0.0,
                current_fuel - fuel_needed
            )

            cumulative_distance += distance

            validated_segments.append({
                "segment_number": index + 1,
                "distance_miles": round(distance, 3),
                "fuel_consumed_gallons": round(fuel_needed, 3),
                "departure_fuel_gallons": round(departure_fuel, 3),
                "arrival_fuel_gallons": round(current_fuel, 3),
                "within_range": True
            })

            if index == len(fuel_stops):
                break

            station = fuel_stops[index]
            price = float(station["price_per_gallon"])

            if not math.isfinite(price) or price <= 0:
                raise RouteValidationError(
                    "Invalid station fuel price."
                )

            fuel_before = current_fuel

            remaining_distance = sum(
                distances[index + 1:]
            )

            target_fuel = min(
                self.TANK_CAPACITY,
                remaining_distance / self.VEHICLE_MPG
            )

            distance_to_next = 0.0

            for next_index in range(
                index + 1,
                len(fuel_stops)
            ):

                distance_to_next += distances[next_index]

                if distance_to_next > self.MAX_RANGE_MILES:
                    break

                next_price = float(
                    fuel_stops[next_index]["price_per_gallon"]
                )

                if next_price < price:

                    target_fuel = (
                        distance_to_next / self.VEHICLE_MPG
                    )

                    break

            gallons_to_purchase = max(
                0.0,
                target_fuel - current_fuel
            )

            current_fuel += gallons_to_purchase

            stop_cost = gallons_to_purchase * price

            total_cost += stop_cost
            total_purchased += gallons_to_purchase

            updated_stops.append({
                **station,
                "distance_along_route_miles": round(
                    cumulative_distance, 3
                ),
                "fuel_before_gallons": round(fuel_before, 3),
                "gallons_to_purchase": round(
                    gallons_to_purchase, 3
                ),
                "fuel_after_gallons": round(current_fuel, 3),
                "stop_cost_usd": round(stop_cost, 2)
            })

        total_distance = sum(distances)

        return {
            "range_validation_passed": True,
            "detour_distance_included": True,
            "route_distance_miles": round(total_distance, 2),
            "total_fuel_required_gallons": round(
                total_distance / self.VEHICLE_MPG, 3
            ),
            "total_fuel_purchased_gallons": round(
                total_purchased, 3
            ),
            "remaining_fuel_gallons": round(current_fuel, 3),
            "total_fuel_cost_usd": round(total_cost, 2),
            "number_of_fuel_stops": len(updated_stops),
            "fuel_stops": updated_stops,
            "validated_segments": validated_segments
        }
