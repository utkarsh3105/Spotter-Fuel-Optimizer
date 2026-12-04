
import math


class OptimizationServiceError(Exception):
    """Raised when a feasible fuel plan cannot be generated."""
    pass


class OptimizationService:

    VEHICLE_MPG = 10
    MAX_RANGE_MILES = 500
    TANK_CAPACITY = MAX_RANGE_MILES / VEHICLE_MPG
    EPSILON = 1e-8

    def optimize(
        self,
        route_distance_miles,
        candidates,
        initial_fuel_gallons=50
    ):

        if (
            not math.isfinite(route_distance_miles)
            or route_distance_miles <= 0
        ):
            raise OptimizationServiceError(
                "Invalid route distance."
            )

        if not 0 <= initial_fuel_gallons <= self.TANK_CAPACITY:
            raise OptimizationServiceError(
                "Invalid initial fuel level."
            )

        # Remove duplicate station records.
        unique_stations = {}

        for station in candidates:

            distance = station["distance_along_route_miles"]
            price = station["price_per_gallon"]

            if not 0 <= distance < route_distance_miles:
                continue

            if not math.isfinite(price) or price <= 0:
                continue

            key = (
                station["opis_id"],
                station["state"],
                station["city"],
                station["address"]
            )

            existing = unique_stations.get(key)

            if existing is None or price < existing["price_per_gallon"]:
                unique_stations[key] = station.copy()

        stations = sorted(
            unique_stations.values(),
            key=lambda s: (
                s["distance_along_route_miles"],
                s["price_per_gallon"]
            )
        )

        # Keep the cheapest candidate at each projected position.
        positions = {}

        for station in stations:

            position = station["distance_along_route_miles"]

            if position not in positions:
                positions[position] = station

        stations = list(positions.values())

        # Destination is a virtual zero-price station.
        stations.append({
            "name": "Destination",
            "distance_along_route_miles": route_distance_miles,
            "price_per_gallon": 0
        })

        current_position = 0.0
        current_fuel = float(initial_fuel_gallons)

        total_cost = 0.0
        total_purchased = 0.0

        fuel_stops = []

        for index, station in enumerate(stations):

            position = station["distance_along_route_miles"]

            distance_to_station = position - current_position

            fuel_needed = distance_to_station / self.VEHICLE_MPG

            if fuel_needed > current_fuel + self.EPSILON:
                raise OptimizationServiceError(
                    "No feasible fuel plan within the "
                    "500-mile range constraint."
                )

            current_fuel = max(
                0.0,
                current_fuel - fuel_needed
            )

            current_position = position

            if index == len(stations) - 1:
                break

            current_price = station["price_per_gallon"]

            cheaper_station = None

            # Find the first cheaper reachable station.
            for next_station in stations[index + 1:]:

                gap = (
                    next_station["distance_along_route_miles"]
                    - current_position
                )

                if gap > self.MAX_RANGE_MILES:
                    break

                if (
                    next_station["price_per_gallon"]
                    < current_price
                ):
                    cheaper_station = next_station
                    break

            if cheaper_station is not None:

                target_fuel = (
                    cheaper_station["distance_along_route_miles"]
                    - current_position
                ) / self.VEHICLE_MPG

            else:

                remaining_distance = (
                    route_distance_miles - current_position
                )

                target_fuel = min(
                    self.TANK_CAPACITY,
                    remaining_distance / self.VEHICLE_MPG
                )

            gallons_to_buy = max(
                0.0,
                target_fuel - current_fuel
            )

            if gallons_to_buy <= self.EPSILON:
                continue

            fuel_before = current_fuel

            current_fuel += gallons_to_buy

            stop_cost = gallons_to_buy * current_price

            total_cost += stop_cost
            total_purchased += gallons_to_buy

            fuel_stops.append({
                **station,
                "fuel_before_gallons": round(fuel_before, 3),
                "gallons_to_purchase": round(gallons_to_buy, 3),
                "fuel_after_gallons": round(current_fuel, 3),
                "stop_cost_usd": round(stop_cost, 2)
            })

        return {
            "optimization_method": "greedy_fixed_route",
            "route_distance_miles": round(
                route_distance_miles, 2
            ),
            "vehicle_mpg": self.VEHICLE_MPG,
            "maximum_range_miles": self.MAX_RANGE_MILES,
            "tank_capacity_gallons": self.TANK_CAPACITY,
            "initial_fuel_gallons": initial_fuel_gallons,
            "total_fuel_required_gallons": round(
                route_distance_miles / self.VEHICLE_MPG, 3
            ),
            "total_fuel_purchased_gallons": round(
                total_purchased, 3
            ),
            "remaining_fuel_gallons": round(
                current_fuel, 3
            ),
            "total_fuel_cost_usd": round(total_cost, 2),
            "number_of_fuel_stops": len(fuel_stops),
            "fuel_stops": fuel_stops,
            "estimated_plan": True,
            "detour_distance_included": False,
            "initial_fuel_cost_included": False,
            "additional_api_calls": 0
        }
