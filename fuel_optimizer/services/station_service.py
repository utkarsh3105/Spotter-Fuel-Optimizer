
import math

from shapely.geometry import LineString, Point
from django.db.models import Q

from fuel_optimizer.models import FuelStation


class StationService:

    EARTH_RADIUS_MILES = 3958.8

    CANADIAN_REGIONS = {
        "AB", "BC", "MB", "NB", "NL",
        "NS", "NT", "NU", "ON", "PE",
        "QC", "SK", "YT"
    }

    @staticmethod
    def haversine(lon1, lat1, lon2, lat2):

        lon1, lat1, lon2, lat2 = map(
            math.radians,
            [lon1, lat1, lon2, lat2]
        )

        dlon = lon2 - lon1
        dlat = lat2 - lat1

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
        )

        return 2 * StationService.EARTH_RADIUS_MILES * (
            math.asin(math.sqrt(min(1, a)))
        )

    def find_nearby_stations(
        self,
        route_coordinates,
        route_distance_miles,
        corridor_miles=10,
        location_mode="estimated"
    ):

        if len(route_coordinates) < 2:
            raise ValueError("Invalid route coordinates.")

        if route_distance_miles <= 0 or corridor_miles <= 0:
            raise ValueError("Invalid distance parameters.")

        if location_mode not in ("estimated", "station_only"):
            raise ValueError("Invalid location mode.")

        mean_latitude = sum(
            p[1] for p in route_coordinates
        ) / len(route_coordinates)

        longitude_scale = math.cos(
            math.radians(mean_latitude)
        )

        route = LineString([
            (lon * longitude_scale, lat)
            for lon, lat in route_coordinates
        ])

        if route.length == 0:
            raise ValueError("Route has zero length.")

        stations = (
            FuelStation.objects
            .exclude(state__in=self.CANADIAN_REGIONS)
            .filter(retail_price__gt=0)
            .filter(
                Q(
                    location_accuracy="station",
                    latitude__isnull=False,
                    longitude__isnull=False
                )
                |
                Q(
                    city_latitude__isnull=False,
                    city_longitude__isnull=False
                )
            )
        )

        if location_mode == "station_only":
            stations = stations.filter(
                location_accuracy="station",
                latitude__isnull=False,
                longitude__isnull=False
            )

        lat_margin = corridor_miles / 69.0

        lon_margin = corridor_miles / (
            69.0 * max(longitude_scale, 0.01)
        )

        min_lat = min(
            p[1] for p in route_coordinates
        ) - lat_margin

        max_lat = max(
            p[1] for p in route_coordinates
        ) + lat_margin

        min_lon = min(
            p[0] for p in route_coordinates
        ) - lon_margin

        max_lon = max(
            p[0] for p in route_coordinates
        ) + lon_margin

        stations = stations.filter(
            Q(
                latitude__range=(min_lat, max_lat),
                longitude__range=(min_lon, max_lon)
            )
            |
            Q(
                city_latitude__range=(min_lat, max_lat),
                city_longitude__range=(min_lon, max_lon)
            )
        )

        candidates = []

        for station in stations.iterator(chunk_size=1000):

            if (
                station.location_accuracy == "station"
                and station.latitude is not None
                and station.longitude is not None
            ):
                lat = station.latitude
                lon = station.longitude
                accuracy = "station"

            else:
                if location_mode == "station_only":
                    continue

                lat = station.city_latitude
                lon = station.city_longitude
                accuracy = "city"

            if lat is None or lon is None:
                continue

            point = Point(
                lon * longitude_scale,
                lat
            )

            projected_distance = route.project(point)

            nearest_point = route.interpolate(
                projected_distance
            )

            nearest_lon = (
                nearest_point.x / longitude_scale
            )

            nearest_lat = nearest_point.y

            distance_from_route = self.haversine(
                lon,
                lat,
                nearest_lon,
                nearest_lat
            )

            if distance_from_route > corridor_miles:
                continue

            progress = projected_distance / route.length

            distance_along_route = (
                progress * route_distance_miles
            )

            candidates.append({
                "opis_id": station.opis_id,
                "name": station.name,
                "address": station.address,
                "city": station.city,
                "state": station.state,
                "price_per_gallon": float(
                    station.retail_price
                ),
                "latitude": lat,
                "longitude": lon,
                "location_accuracy": accuracy,
                "distance_from_route_miles": round(
                    distance_from_route, 3
                ),
                "distance_along_route_miles": round(
                    distance_along_route, 3
                )
            })

        candidates.sort(
            key=lambda station: (
                station["distance_along_route_miles"],
                station["price_per_gallon"]
            )
        )

        return candidates
