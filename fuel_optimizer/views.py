import math
import time

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from fuel_optimizer.serializers import RouteOptimizationSerializer
from fuel_optimizer.services.map_service import MapService

from fuel_optimizer.services.geocoding_service import (
    GeocodingService,
    LocationNotFoundError,
    GeocodingAPIError,
    geocoding_api_calls
)

from fuel_optimizer.services.routing_service import (
    RoutingService,
    RoutingServiceError
)

from fuel_optimizer.services.station_service import StationService

from fuel_optimizer.services.optimization_service import (
    OptimizationService,
    OptimizationServiceError
)

from fuel_optimizer.services.validation_service import (
    ValidationService,
    RouteValidationError
)


geocoding_service = None


class RouteOptimizationView(APIView):

    def post(self, request):

        global geocoding_service

        request_start = time.perf_counter()

        serializer = RouteOptimizationSerializer(
            data=request.data
        )

        if not serializer.is_valid():

            return Response(
                {
                    "success": False,
                    "errors": serializer.errors
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        start = data["start"]
        finish = data["finish"]
        initial_fuel = data["initial_fuel_gallons"]
        location_mode = data["location_mode"]

        if not math.isfinite(initial_fuel):

            return Response(
                {
                    "success": False,
                    "error": "Initial fuel must be finite."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        tracking_token = geocoding_api_calls.set(0)

        try:

            # Step 1: Initialize services.

            if geocoding_service is None:
                geocoding_service = GeocodingService()

            routing_service = RoutingService()
            station_service = StationService()
            optimizer = OptimizationService()
            validator = ValidationService()

            # Step 2: Geocode locations.

            geocoding_start = time.perf_counter()
            start_coordinates = geocoding_service.geocode(start)
            finish_coordinates = geocoding_service.geocode(finish)
            geocoding_time = time.perf_counter() - geocoding_start
            geocoding_calls = geocoding_api_calls.get()

            if start_coordinates == finish_coordinates:

                return Response(
                    {
                        "success": False,
                        "error": (
                            "Start and finish resolve "
                            "to the same location."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Step 3: Retrieve original route.

            route = routing_service.get_route(
                start_coordinates,
                finish_coordinates
            )

            original_distance = route["distance_miles"]
            routing_api_calls = route["api_calls"]
            routing_time = route["execution_time_seconds"]

            # Step 4: Find nearby stations.

            station_start = time.perf_counter()

            candidates = station_service.find_nearby_stations(
                route["coordinates"],
                route["distance_miles"],
                location_mode=location_mode
            )

            station_time = (
                time.perf_counter() - station_start
            )

            # Step 5: Generate initial fuel plan.

            optimization_start = time.perf_counter()

            plan = optimizer.optimize(
                route["distance_miles"],
                candidates,
                initial_fuel_gallons=initial_fuel
            )

            optimization_time = (
                time.perf_counter() - optimization_start
            )

            # Step 6: Validate station-level route.

            validation_start = time.perf_counter()

            range_validated = False
            additional_routing_calls = 0
            route_distance_change = None

            if location_mode == "station_only":

                fuel_stops = plan["fuel_stops"]

                if any(
                    station["location_accuracy"] != "station"
                    for station in fuel_stops
                ):
                    raise RouteValidationError(
                        "Station-only mode requires station-level coordinates."
                    )

                if fuel_stops:

                    waypoints = [start_coordinates]

                    for station in fuel_stops:

                        waypoints.append([
                            station["longitude"],
                            station["latitude"]
                        ])

                    waypoints.append(finish_coordinates)

                    validated_route = (
                        routing_service.get_route_with_waypoints(
                            waypoints
                        )
                    )

                    additional_routing_calls = (
                        validated_route["api_calls"]
                    )

                    routing_api_calls += additional_routing_calls

                    routing_time += validated_route[
                        "execution_time_seconds"
                    ]

                else:

                    # No extra routing call is needed.
                    validated_route = route

                validated_plan = (
                    validator.validate_and_recalculate(
                        validated_route,
                        fuel_stops,
                        initial_fuel_gallons=initial_fuel
                    )
                )

                plan.update(validated_plan)

                plan["optimization_method"] = (
                    "greedy_with_road_segment_validation"
                )

                plan["additional_api_calls"] = (
                    additional_routing_calls
                )

                plan["detour_distance_included"] = bool(fuel_stops)

                # OSM matches remain independently unverified.
                plan["estimated_plan"] = True

                route = validated_route

                range_validated = True

                route_distance_change = round(
                    route["distance_miles"] - original_distance,
                    3
                )

            else:

                plan["range_validation_passed"] = None

            validation_time = (
                time.perf_counter() - validation_start
            )

            # Step 7: Generate interactive map.

            map_start = time.perf_counter()

            map_service = MapService()

            map_path = map_service.generate_map(
                start=start,
                finish=finish,
                start_coordinates=start_coordinates,
                finish_coordinates=finish_coordinates,
                route=route,
                plan=plan
            )

            map_url = request.build_absolute_uri(map_path)

            map_time = time.perf_counter() - map_start

            # Step 8: Prepare warnings.

            warnings = [
                "Fuel cost excludes the value of initial fuel.",
                "Fuel prices are based on the supplied dataset."
            ]

            if location_mode == "estimated":

                warnings.extend([
                    "City-level station estimates are allowed.",
                    "Actual road detours are not included.",
                    "Fuel range is based on projected route positions."
                ])

            else:

                warnings.extend([
                    "Fuel balance validated using road segment distances.",
                    "OSM station matches are not independently verified.",
                    "Optimization is limited to the selected fuel stops."
                ])

            warnings.append(
                "This is not an independently verified driving itinerary."
            )

            # Step 9: Build API response.

            response_data = {

                "success": True,
                "location_mode": location_mode,

                "start": {
                    "location": start,
                    "coordinates": start_coordinates
                },

                "finish": {
                    "location": finish,
                    "coordinates": finish_coordinates
                },

                "route": {

                    "original_distance_miles": round(
                        original_distance, 2
                    ),

                    "distance_miles": round(
                        route["distance_miles"], 2
                    ),

                    "route_distance_change_miles": (
                        route_distance_change
                    ),

                    "duration_hours": round(
                        route["duration_hours"], 2
                    ),

                    "geometry": route["geometry"],

                    "segments": route["segments"]
                },

                "fuel_optimization": plan,

                "validation": {

                    "road_range_validated": range_validated,

                    "detour_distance_included": plan[
                        "detour_distance_included"
                    ],

                    "station_locations_verified": False,

                    "additional_routing_calls": (
                        additional_routing_calls
                    )
                },

                "map": {
                    "url": map_url,
                    "format": "interactive_html"
                },

                "station_summary": {

                    "total_candidates": len(candidates),

                    "station_level_candidates": sum(
                        station["location_accuracy"] == "station"
                        for station in candidates
                    ),

                    "approximate_location_candidates": sum(
                        station["location_accuracy"] == "city"
                        for station in candidates
                    )
                },

                "performance": {

                    "geocoding_seconds": round(geocoding_time, 4),

                    "routing_seconds": round(
                        routing_time, 4
                    ),

                    "station_search_seconds": round(
                        station_time, 4
                    ),

                    "optimization_seconds": round(
                        optimization_time, 6
                    ),

                    "validation_seconds": round(
                        validation_time, 4
                    ),

                    "map_generation_seconds": round(
                        map_time, 4
                    ),

                    "total_processing_seconds": round(
                        time.perf_counter() - request_start,
                        4
                    ),

                    "geocoding_api_calls": geocoding_calls,
                    "geocoding_cache_hits": 2 - geocoding_calls,
                    "routing_api_calls": routing_api_calls,
                    "total_external_api_calls": geocoding_calls + routing_api_calls,
                    "geocoding_cache": geocoding_service.get_cache_stats()
                },

                "warnings": warnings
            }

            return Response(
                response_data,
                status=status.HTTP_200_OK
            )

        except LocationNotFoundError as error:

            return Response(
                {
                    "success": False,
                    "error_code": "LOCATION_NOT_FOUND",
                    "error": str(error)
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )

        except GeocodingAPIError as error:
            return Response(
                {"success": False, "error_code": "GEOCODING_API_ERROR", "error": str(error)},
                status=status.HTTP_502_BAD_GATEWAY
            )

        except RoutingServiceError as error:

            return Response(
                {
                    "success": False,
                    "error_code": "ROUTING_API_ERROR",
                    "error": str(error)
                },
                status=status.HTTP_502_BAD_GATEWAY
            )

        except (
            OptimizationServiceError,
            RouteValidationError
        ) as error:

            return Response(
                {
                    "success": False,
                    "location_mode": location_mode,
                    "error_code": "INFEASIBLE_FUEL_PLAN",
                    "error": str(error)
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )

        finally:
            geocoding_api_calls.reset(tracking_token)
