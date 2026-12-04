
from fuel_optimizer.services.validation_service import (
    ValidationService,
    RouteValidationError
)

validator = ValidationService()

fuel_stops = [
    {
        "name": "Test Fuel Station",
        "price_per_gallon": 3.10,
        "location_accuracy": "station"
    }
]

print("\nTEST 1: VALID ROUTE")
print("-" * 45)

route = {
    "segments": [
        {"distance_miles": 395.12},
        {"distance_miles": 402.44}
    ]
}

result = validator.validate_and_recalculate(
    route,
    fuel_stops,
    initial_fuel_gallons=50
)

assert result["range_validation_passed"]
assert abs(result["total_fuel_cost_usd"] - 92.24) < 0.01
assert result["remaining_fuel_gallons"] == 0

print("Range validation:", result["range_validation_passed"])
print("Total distance:", result["route_distance_miles"])
print("Fuel required:", result["total_fuel_required_gallons"])
print("Fuel purchased:", result["total_fuel_purchased_gallons"])
print("Total cost: $", result["total_fuel_cost_usd"])
print("Remaining fuel:", result["remaining_fuel_gallons"])
print("TEST PASSED")


print("\nTEST 2: RANGE EXCEEDED")
print("-" * 45)

invalid_route = {
    "segments": [
        {"distance_miles": 550},
        {"distance_miles": 250}
    ]
}

try:
    validator.validate_and_recalculate(
        invalid_route,
        fuel_stops
    )
except RouteValidationError as error:
    print("Correctly rejected:", error)
    print("TEST PASSED")
else:
    raise AssertionError("Invalid route was accepted.")


print("\nTEST 3: INSUFFICIENT INITIAL FUEL")
print("-" * 45)

try:
    validator.validate_and_recalculate(
        route,
        fuel_stops,
        initial_fuel_gallons=20
    )
except RouteValidationError as error:
    print("Correctly rejected:", error)
    print("TEST PASSED")
else:
    raise AssertionError("Insufficient fuel was accepted.")


print("\nTEST 4: SHORT ROUTE WITHOUT FUEL STOPS")
print("-" * 45)

short_route = {
    "segments": [
        {"distance_miles": 300}
    ]
}

result = validator.validate_and_recalculate(
    short_route,
    [],
    initial_fuel_gallons=50
)

assert result["remaining_fuel_gallons"] == 20
assert result["total_fuel_cost_usd"] == 0

print("Fuel stops:", result["number_of_fuel_stops"])
print("Remaining fuel:", result["remaining_fuel_gallons"])
print("Total cost: $", result["total_fuel_cost_usd"])
print("TEST PASSED")

print("\nALL VALIDATION TESTS PASSED")
