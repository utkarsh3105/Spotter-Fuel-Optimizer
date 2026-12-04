
import os
import math
import time

import requests
from dotenv import load_dotenv

load_dotenv()


class RoutingServiceError(Exception):
    """Custom exception for routing service failures."""
    pass


class RoutingService:

    BASE_URL = (
        "https://api.heigit.org"
        "/openrouteservice/v2/directions/driving-car/geojson"
    )

    METERS_PER_MILE = 1609.344
    VEHICLE_MPG = 10
    MAX_RANGE_MILES = 500
    TIMEOUT = 30

    def __init__(self):

        self.api_key = os.getenv("ORS_API_KEY", "").strip()

        if not self.api_key:
            raise RoutingServiceError(
                "ORS_API_KEY is not configured."
            )

    def get_route(
        self,
        start_coordinates,
        end_coordinates
    ):

        return self.get_route_with_waypoints([
            start_coordinates,
            end_coordinates
        ])

    def get_route_with_waypoints(self, waypoints):

        if len(waypoints) < 2:
            raise RoutingServiceError(
                "At least two waypoints are required."
            )

        for point in waypoints:

            if len(point) != 2:
                raise RoutingServiceError(
                    "Invalid waypoint coordinates."
                )

            lon, lat = point

            if (
                not math.isfinite(lon)
                or not math.isfinite(lat)
                or not -180 <= lon <= 180
                or not -90 <= lat <= 90
            ):
                raise RoutingServiceError(
                    "Invalid waypoint coordinates."
                )

        headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json"
        }

        payload = {
            "coordinates": waypoints
        }

        start_time = time.perf_counter()

        try:

            response = requests.post(
                self.BASE_URL,
                headers=headers,
                json=payload,
                timeout=self.TIMEOUT
            )

            response.raise_for_status()

            data = response.json()

            route = data["features"][0]
            properties = route["properties"]
            summary = properties["summary"]

            distance_miles = (
                summary["distance"] / self.METERS_PER_MILE
            )

            duration_hours = summary["duration"] / 3600

            fuel_required = (
                distance_miles / self.VEHICLE_MPG
            )

            segments = []

            for index, segment in enumerate(
                properties.get("segments", [])
            ):

                segment_distance = (
                    segment["distance"]
                    / self.METERS_PER_MILE
                )

                segments.append({
                    "segment_number": index + 1,
                    "distance_miles": segment_distance,
                    "duration_hours": (
                        segment["duration"] / 3600
                    ),
                    "fuel_required_gallons": (
                        segment_distance / self.VEHICLE_MPG
                    ),
                    "within_maximum_range": (
                        segment_distance <= self.MAX_RANGE_MILES
                    )
                })

            if len(segments) != len(waypoints) - 1:
                raise RoutingServiceError(
                    "Unexpected routing segment count."
                )

            return {
                "distance_miles": distance_miles,
                "duration_hours": duration_hours,
                "fuel_required_gallons": fuel_required,
                "max_range_miles": self.MAX_RANGE_MILES,
                "tank_capacity_gallons": (
                    self.MAX_RANGE_MILES / self.VEHICLE_MPG
                ),
                "coordinates": route["geometry"]["coordinates"],
                "geometry": route["geometry"],
                "segments": segments,
                "waypoint_count": len(waypoints),
                "api_calls": 1,
                "execution_time_seconds": round(
                    time.perf_counter() - start_time, 3
                )
            }

        except requests.Timeout:
            raise RoutingServiceError(
                "Routing API request timed out."
            ) from None

        except requests.HTTPError as error:
            raise RoutingServiceError(
                f"Routing API returned HTTP "
                f"{error.response.status_code}."
            ) from None

        except requests.RequestException:
            raise RoutingServiceError(
                "Unable to connect to routing API."
            ) from None

        except (KeyError, IndexError, ValueError, TypeError):
            raise RoutingServiceError(
                "Invalid routing API response."
            ) from None
