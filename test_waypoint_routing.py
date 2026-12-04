
from fuel_optimizer.services.routing_service import (
    RoutingService
)

service = RoutingService()

waypoints = [
    [-74.0060, 40.7128],    # New York
    [-80.6495, 41.0998],    # Youngstown
    [-87.6298, 41.8781]     # Chicago
]

route = service.get_route_with_waypoints(waypoints)

print("\nWAYPOINT ROUTING TEST")
print("-" * 45)

print("Total distance:", round(route["distance_miles"], 2))
print("Total duration:", round(route["duration_hours"], 2))
print("Waypoints:", route["waypoint_count"])
print("API calls:", route["api_calls"])
print("Execution time:", route["execution_time_seconds"])

print("\nSEGMENT DETAILS")

for segment in route["segments"]:

    print(
        f"Segment {segment['segment_number']}: "
        f"{segment['distance_miles']:.2f} miles | "
        f"Fuel: {segment['fuel_required_gallons']:.2f} gallons | "
        f"Within range: {segment['within_maximum_range']}"
    )
