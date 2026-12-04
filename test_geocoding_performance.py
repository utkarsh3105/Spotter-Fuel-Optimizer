
import time

from fuel_optimizer.services.geocoding_service import (
    GeocodingService
)

service = GeocodingService()

locations = [
    "New York, NY",
    "Chicago, IL",
    "  NEW YORK, NY  ",
    "Chicago, IL"
]

print("\nGEOCODING PERFORMANCE TEST")
print("-" * 50)

for location in locations:

    before = service.get_cache_stats()

    start_time = time.perf_counter()

    coordinates = service.geocode(location)

    elapsed = time.perf_counter() - start_time

    after = service.get_cache_stats()

    api_calls = (
        after["cache_misses"]
        - before["cache_misses"]
    )

    print(f"\nLocation: {location}")
    print("Coordinates:", coordinates)
    print("Time:", round(elapsed * 1000, 4), "ms")
    print("External API calls:", api_calls)

    print(
        "Source:",
        "External API" if api_calls else "Cache"
    )

stats = service.get_cache_stats()

print("\nFINAL CACHE STATISTICS")
print("-" * 50)

for key, value in stats.items():
    print(f"{key}: {value}")

assert stats["cache_hits"] == 2
assert stats["cache_misses"] == 2

print("\nALL CACHE TESTS PASSED")

