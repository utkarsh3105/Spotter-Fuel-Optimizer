
from django.test import SimpleTestCase

from fuel_optimizer.services.optimization_service import (
    OptimizationService,
    OptimizationServiceError
)


class OptimizationServiceTests(SimpleTestCase):

    def setUp(self):
        self.optimizer = OptimizationService()

    def make_station(self, station_id, distance, price):

        return {
            "opis_id": station_id,
            "name": f"Test Station {station_id}",
            "address": "Test Highway",
            "city": "Test City",
            "state": "OH",
            "price_per_gallon": price,
            "latitude": 40.0,
            "longitude": -82.0,
            "location_accuracy": "station",
            "distance_from_route_miles": 0.0,
            "distance_along_route_miles": distance
        }

    def test_short_trip_requires_no_refueling(self):

        plan = self.optimizer.optimize(300, [])

        self.assertEqual(plan["number_of_fuel_stops"], 0)
        self.assertEqual(plan["total_fuel_cost_usd"], 0)
        self.assertEqual(plan["remaining_fuel_gallons"], 20)

    def test_exact_maximum_range(self):

        plan = self.optimizer.optimize(500, [])

        self.assertEqual(plan["number_of_fuel_stops"], 0)
        self.assertEqual(plan["remaining_fuel_gallons"], 0)

    def test_long_trip_requires_refueling(self):

        stations = [
            self.make_station(1, 400, 3.20)
        ]

        plan = self.optimizer.optimize(800, stations)

        self.assertEqual(plan["number_of_fuel_stops"], 1)
        self.assertAlmostEqual(
            plan["total_fuel_purchased_gallons"], 30
        )
        self.assertAlmostEqual(
            plan["total_fuel_cost_usd"], 96
        )

    def test_cheaper_station_is_preferred(self):

        stations = [
            self.make_station(1, 200, 3.80),
            self.make_station(2, 400, 3.20),
            self.make_station(3, 600, 3.90)
        ]

        plan = self.optimizer.optimize(800, stations)

        self.assertEqual(plan["number_of_fuel_stops"], 1)
        self.assertEqual(plan["fuel_stops"][0]["opis_id"], 2)
        self.assertAlmostEqual(
            plan["total_fuel_cost_usd"], 96
        )

    def test_long_trip_without_stations(self):

        with self.assertRaises(OptimizationServiceError):
            self.optimizer.optimize(800, [])

    def test_unreachable_station(self):

        stations = [
            self.make_station(1, 600, 3.00)
        ]

        with self.assertRaises(OptimizationServiceError):
            self.optimizer.optimize(900, stations)

    def test_unreachable_gap_between_stations(self):

        stations = [
            self.make_station(1, 300, 3.00),
            self.make_station(2, 900, 3.20)
        ]

        with self.assertRaises(OptimizationServiceError):
            self.optimizer.optimize(1100, stations)

    def test_duplicate_station_records(self):

        stations = [
            self.make_station(1, 400, 3.50),
            self.make_station(1, 400, 3.20)
        ]

        plan = self.optimizer.optimize(800, stations)

        self.assertEqual(plan["number_of_fuel_stops"], 1)
        self.assertEqual(
            plan["fuel_stops"][0]["price_per_gallon"],
            3.20
        )

    def test_tank_capacity_constraint(self):

        stations = [
            self.make_station(1, 300, 3.00),
            self.make_station(2, 700, 3.50),
            self.make_station(3, 1100, 3.20)
        ]

        plan = self.optimizer.optimize(1400, stations)

        for stop in plan["fuel_stops"]:

            self.assertLessEqual(
                stop["fuel_after_gallons"], 50
            )

            self.assertGreaterEqual(
                stop["fuel_before_gallons"], 0
            )

        self.assertAlmostEqual(
            plan["total_fuel_purchased_gallons"], 90
        )

    def test_invalid_route_distance(self):

        for distance in [0, -100, float("nan")]:

            with self.subTest(distance=distance):

                with self.assertRaises(
                    OptimizationServiceError
                ):
                    self.optimizer.optimize(distance, [])

    def test_invalid_initial_fuel(self):

        for fuel in [-1, 51]:

            with self.subTest(fuel=fuel):

                with self.assertRaises(
                    OptimizationServiceError
                ):
                    self.optimizer.optimize(
                        300,
                        [],
                        initial_fuel_gallons=fuel
                    )

    def test_partial_initial_fuel(self):

        stations = [
            self.make_station(1, 100, 3.00)
        ]

        plan = self.optimizer.optimize(
            300,
            stations,
            initial_fuel_gallons=20
        )

        self.assertAlmostEqual(
            plan["total_fuel_purchased_gallons"], 10
        )

        self.assertAlmostEqual(
            plan["total_fuel_cost_usd"], 30
        )

    def test_fuel_conservation(self):

        stations = [
            self.make_station(1, 350, 3.10),
            self.make_station(2, 700, 3.00)
        ]

        plan = self.optimizer.optimize(1000, stations)

        available_fuel = (
            plan["initial_fuel_gallons"]
            + plan["total_fuel_purchased_gallons"]
        )

        used_and_remaining = (
            plan["total_fuel_required_gallons"]
            + plan["remaining_fuel_gallons"]
        )

        self.assertAlmostEqual(
            available_fuel,
            used_and_remaining,
            places=3
        )


from fuel_optimizer.serializers import (
    RouteOptimizationSerializer
)


class SerializerTests(SimpleTestCase):

    def setUp(self):

        self.valid_data = {
            "start": "New York, NY",
            "finish": "Chicago, IL"
        }

    def test_valid_request(self):

        serializer = RouteOptimizationSerializer(
            data=self.valid_data
        )

        self.assertTrue(serializer.is_valid())

    def test_default_initial_fuel(self):

        serializer = RouteOptimizationSerializer(
            data=self.valid_data
        )

        self.assertTrue(serializer.is_valid())

        self.assertEqual(
            serializer.validated_data[
                "initial_fuel_gallons"
            ],
            50.0
        )

    def test_default_location_mode(self):

        serializer = RouteOptimizationSerializer(
            data=self.valid_data
        )

        self.assertTrue(serializer.is_valid())

        self.assertEqual(
            serializer.validated_data["location_mode"],
            "estimated"
        )

    def test_missing_start(self):

        serializer = RouteOptimizationSerializer(
            data={"finish": "Chicago, IL"}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("start", serializer.errors)

    def test_missing_finish(self):

        serializer = RouteOptimizationSerializer(
            data={"start": "New York, NY"}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("finish", serializer.errors)

    def test_empty_location(self):

        serializer = RouteOptimizationSerializer(
            data={
                "start": "   ",
                "finish": "Chicago, IL"
            }
        )

        self.assertFalse(serializer.is_valid())

    def test_same_start_and_finish(self):

        serializer = RouteOptimizationSerializer(
            data={
                "start": "New York, NY",
                "finish": "  NEW YORK, NY  "
            }
        )

        self.assertFalse(serializer.is_valid())

    def test_location_normalization(self):

        serializer = RouteOptimizationSerializer(
            data={
                "start": "  New   York, NY  ",
                "finish": "Chicago, IL"
            }
        )

        self.assertTrue(serializer.is_valid())

        self.assertEqual(
            serializer.validated_data["start"],
            "New York, NY"
        )

    def test_invalid_initial_fuel(self):

        for fuel in [
            -1,
            51,
            float("nan"),
            float("inf"),
            "invalid"
        ]:

            with self.subTest(fuel=fuel):

                serializer = RouteOptimizationSerializer(
                    data={
                        **self.valid_data,
                        "initial_fuel_gallons": fuel
                    }
                )

                self.assertFalse(serializer.is_valid())

    def test_valid_fuel_boundaries(self):

        for fuel in [0, 25, 50]:

            with self.subTest(fuel=fuel):

                serializer = RouteOptimizationSerializer(
                    data={
                        **self.valid_data,
                        "initial_fuel_gallons": fuel
                    }
                )

                self.assertTrue(serializer.is_valid())

    def test_invalid_location_mode(self):

        serializer = RouteOptimizationSerializer(
            data={
                **self.valid_data,
                "location_mode": "invalid"
            }
        )

        self.assertFalse(serializer.is_valid())

    def test_station_only_mode(self):

        serializer = RouteOptimizationSerializer(
            data={
                **self.valid_data,
                "location_mode": "station_only"
            }
        )

        self.assertTrue(serializer.is_valid())

    def test_location_maximum_length(self):

        serializer = RouteOptimizationSerializer(
            data={
                "start": "A" * 256,
                "finish": "Chicago, IL"
            }
        )

        self.assertFalse(serializer.is_valid())


from unittest.mock import patch, Mock

import requests

from fuel_optimizer.services.geocoding_service import (
    GeocodingService,
    LocationNotFoundError,
    GeocodingAPIError
)


class GeocodingServiceTests(SimpleTestCase):

    def setUp(self):

        with patch.dict(
            "os.environ",
            {"ORS_API_KEY": "test-api-key"}
        ):
            self.service = GeocodingService()

        self.service._geocode_cached.cache_clear()

        self.addCleanup(
            self.service._geocode_cached.cache_clear
        )

    def make_response(
        self,
        country="USA",
        coordinates=None
    ):

        if coordinates is None:
            coordinates = [-74.0060, 40.7128]

        response = Mock()

        response.json.return_value = {
            "features": [
                {
                    "properties": {
                        "country_a": country
                    },
                    "geometry": {
                        "coordinates": coordinates
                    }
                }
            ]
        }

        return response

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_successful_geocoding(self, mock_get):

        mock_get.return_value = self.make_response()

        coordinates = self.service.geocode(
            "New York, NY"
        )

        self.assertEqual(
            coordinates,
            [-74.0060, 40.7128]
        )

        mock_get.assert_called_once()

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_cache_prevents_duplicate_calls(self, mock_get):

        mock_get.return_value = self.make_response()

        first = self.service.geocode("New York, NY")
        second = self.service.geocode("New York, NY")

        self.assertEqual(first, second)
        mock_get.assert_called_once()

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_normalized_location_uses_cache(self, mock_get):

        mock_get.return_value = self.make_response()

        self.service.geocode("New York, NY")
        self.service.geocode("  NEW   YORK, NY  ")

        mock_get.assert_called_once()

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_cache_statistics(self, mock_get):

        mock_get.return_value = self.make_response()

        self.service.geocode("New York, NY")
        self.service.geocode("New York, NY")

        stats = self.service.get_cache_stats()

        self.assertEqual(stats["cache_hits"], 1)
        self.assertEqual(stats["cache_misses"], 1)
        self.assertEqual(stats["cached_locations"], 1)
        self.assertEqual(
            stats["cache_hit_rate_percent"], 50.0
        )

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_location_not_found(self, mock_get):

        response = Mock()
        response.json.return_value = {"features": []}

        mock_get.return_value = response

        with self.assertRaises(LocationNotFoundError):
            self.service.geocode("Unknown Location")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_non_usa_location_rejected(self, mock_get):

        mock_get.return_value = self.make_response(
            country="CAN"
        )

        with self.assertRaises(LocationNotFoundError):
            self.service.geocode("Toronto, Canada")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_api_timeout(self, mock_get):

        mock_get.side_effect = requests.Timeout()

        with self.assertRaises(GeocodingAPIError):
            self.service.geocode("New York, NY")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_connection_failure(self, mock_get):

        mock_get.side_effect = requests.ConnectionError()

        with self.assertRaises(GeocodingAPIError):
            self.service.geocode("New York, NY")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_rate_limit_error(self, mock_get):

        response = Mock()
        response.status_code = 429

        mock_get.return_value.raise_for_status.side_effect = (
            requests.HTTPError(response=response)
        )

        with self.assertRaises(GeocodingAPIError):
            self.service.geocode("New York, NY")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_invalid_coordinates(self, mock_get):

        mock_get.return_value = self.make_response(
            coordinates=[200, 100]
        )

        with self.assertRaises(GeocodingAPIError):
            self.service.geocode("New York, NY")

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_empty_location(self, mock_get):

        with self.assertRaises(LocationNotFoundError):
            self.service.geocode("   ")

        mock_get.assert_not_called()

    @patch("fuel_optimizer.services.geocoding_service.requests.get")
    def test_failed_requests_are_not_cached(self, mock_get):

        mock_get.side_effect = requests.Timeout()

        for _ in range(2):

            with self.assertRaises(GeocodingAPIError):
                self.service.geocode("New York, NY")

        self.assertEqual(mock_get.call_count, 2)


from fuel_optimizer.services.validation_service import (
    ValidationService,
    RouteValidationError
)


class RouteValidationTests(SimpleTestCase):

    def setUp(self):
        self.validator = ValidationService()

    def make_route(self, distances):

        return {
            "segments": [
                {
                    "segment_number": index + 1,
                    "distance_miles": distance
                }
                for index, distance in enumerate(distances)
            ]
        }

    def make_station(self, price=3.10):

        return {
            "opis_id": 1,
            "name": "Test Fuel Station",
            "price_per_gallon": price,
            "location_accuracy": "station"
        }

    def test_valid_route_with_refueling(self):

        result = self.validator.validate_and_recalculate(
            self.make_route([395.12, 402.44]),
            [self.make_station()],
            initial_fuel_gallons=50
        )

        self.assertTrue(
            result["range_validation_passed"]
        )

        self.assertAlmostEqual(
            result["route_distance_miles"], 797.56
        )

        self.assertAlmostEqual(
            result["total_fuel_purchased_gallons"],
            29.756
        )

        self.assertAlmostEqual(
            result["total_fuel_cost_usd"], 92.24
        )

    def test_segment_exceeds_maximum_range(self):

        with self.assertRaises(RouteValidationError):

            self.validator.validate_and_recalculate(
                self.make_route([550, 250]),
                [self.make_station()]
            )

    def test_insufficient_initial_fuel(self):

        with self.assertRaises(RouteValidationError):

            self.validator.validate_and_recalculate(
                self.make_route([300, 200]),
                [self.make_station()],
                initial_fuel_gallons=20
            )

    def test_short_route_without_refueling(self):

        result = self.validator.validate_and_recalculate(
            self.make_route([300]),
            []
        )

        self.assertTrue(
            result["range_validation_passed"]
        )

        self.assertEqual(
            result["total_fuel_cost_usd"], 0
        )

        self.assertEqual(
            result["remaining_fuel_gallons"], 20
        )

    def test_exact_maximum_range(self):

        result = self.validator.validate_and_recalculate(
            self.make_route([500]),
            []
        )

        self.assertTrue(
            result["range_validation_passed"]
        )

        self.assertEqual(
            result["remaining_fuel_gallons"], 0
        )

    def test_segment_count_mismatch(self):

        with self.assertRaises(RouteValidationError):

            self.validator.validate_and_recalculate(
                self.make_route([300, 200]),
                []
            )

    def test_invalid_segment_distance(self):

        for distance in [
            -100,
            float("nan"),
            float("inf")
        ]:

            with self.subTest(distance=distance):

                with self.assertRaises(
                    RouteValidationError
                ):

                    self.validator.validate_and_recalculate(
                        self.make_route([distance]),
                        []
                    )

    def test_invalid_initial_fuel(self):

        for fuel in [-1, 51, float("nan")]:

            with self.subTest(fuel=fuel):

                with self.assertRaises(
                    RouteValidationError
                ):

                    self.validator.validate_and_recalculate(
                        self.make_route([300]),
                        [],
                        initial_fuel_gallons=fuel
                    )

    def test_invalid_station_price(self):

        for price in [0, -3, float("nan")]:

            with self.subTest(price=price):

                with self.assertRaises(
                    RouteValidationError
                ):

                    self.validator.validate_and_recalculate(
                        self.make_route([400, 400]),
                        [self.make_station(price)]
                    )

    def test_fuel_conservation(self):

        result = self.validator.validate_and_recalculate(
            self.make_route([400, 400]),
            [self.make_station()],
            initial_fuel_gallons=50
        )

        available_fuel = (
            50 + result["total_fuel_purchased_gallons"]
        )

        consumed_and_remaining = (
            result["total_fuel_required_gallons"]
            + result["remaining_fuel_gallons"]
        )

        self.assertAlmostEqual(
            available_fuel,
            consumed_and_remaining,
            places=3
        )

    def test_tank_capacity_constraint(self):

        result = self.validator.validate_and_recalculate(
            self.make_route([400, 400, 400]),
            [
                self.make_station(3.10),
                self.make_station(3.50)
            ]
        )

        for stop in result["fuel_stops"]:

            self.assertLessEqual(
                stop["fuel_after_gallons"], 50
            )

            self.assertGreaterEqual(
                stop["fuel_before_gallons"], 0
            )


from rest_framework.test import APIClient

from fuel_optimizer.services.routing_service import (
    RoutingServiceError
)

from fuel_optimizer.services.geocoding_service import (
    geocoding_api_calls
)


class RouteAPIIntegrationTests(SimpleTestCase):

    def setUp(self):

        self.client = APIClient()

        self.url = "/api/optimize-route/"

        self.payload = {
            "start": "New York, NY",
            "finish": "Chicago, IL",
            "initial_fuel_gallons": 50,
            "location_mode": "estimated"
        }

        self.start_coordinates = [-74.0060, 40.7128]
        self.finish_coordinates = [-87.6298, 41.8781]

        self.station = {
            "opis_id": 1,
            "name": "Test Fuel Station",
            "address": "Test Highway",
            "city": "Test City",
            "state": "OH",
            "price_per_gallon": 3.20,
            "latitude": 41.0,
            "longitude": -81.0,
            "location_accuracy": "station",
            "distance_from_route_miles": 0.0,
            "distance_along_route_miles": 400.0
        }

        self.geocoder = self.start_patch(
            "fuel_optimizer.views.geocoding_service"
        )

        self.geocoder.geocode.side_effect = (
            self.mock_geocode
        )

        self.geocoder.get_cache_stats.return_value = {
            "cache_hits": 0,
            "cache_misses": 2,
            "cached_locations": 2,
            "cache_capacity": 1024,
            "cache_hit_rate_percent": 0
        }

        self.routing = self.start_patch(
            "fuel_optimizer.views.RoutingService"
        ).return_value

        self.routing.get_route.return_value = (
            self.make_route([800])
        )

        self.routing.get_route_with_waypoints.return_value = (
            self.make_route([410, 400])
        )

        self.station_service = self.start_patch(
            "fuel_optimizer.views.StationService"
        ).return_value

        self.station_service.find_nearby_stations.return_value = [
            self.station
        ]

        self.map_service = self.start_patch(
            "fuel_optimizer.views.MapService"
        ).return_value

        self.map_service.generate_map.return_value = (
            "/media/maps/test-route.html"
        )

    def start_patch(self, target):

        patcher = patch(target)
        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked

    def mock_geocode(self, location):

        geocoding_api_calls.set(
            geocoding_api_calls.get() + 1
        )

        if location == "New York, NY":
            return self.start_coordinates

        return self.finish_coordinates

    def make_route(self, distances):

        coordinates = [
            self.start_coordinates,
            self.finish_coordinates
        ]

        return {
            "distance_miles": sum(distances),
            "duration_hours": 14.0,
            "coordinates": coordinates,
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "segments": [
                {
                    "segment_number": index + 1,
                    "distance_miles": distance
                }
                for index, distance in enumerate(distances)
            ],
            "api_calls": 1,
            "execution_time_seconds": 0.5
        }

    def send_request(self, **changes):

        return self.client.post(
            self.url,
            {**self.payload, **changes},
            format="json"
        )

    def test_successful_estimated_route(self):

        response = self.send_request()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data["success"])

        self.assertEqual(
            data["route"]["distance_miles"], 800
        )

        self.assertAlmostEqual(
            data["fuel_optimization"]["total_fuel_cost_usd"],
            96.0
        )

        self.assertFalse(
            data["validation"]["road_range_validated"]
        )

        self.routing.get_route_with_waypoints.assert_not_called()

    def test_missing_required_input(self):

        response = self.client.post(
            self.url,
            {"finish": "Chicago, IL"},
            format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

        self.geocoder.geocode.assert_not_called()

    def test_invalid_fuel_input(self):

        response = self.send_request(
            initial_fuel_gallons=51
        )

        self.assertEqual(response.status_code, 400)

        self.geocoder.geocode.assert_not_called()

    def test_same_start_and_finish(self):

        response = self.send_request(
            finish="New York, NY"
        )

        self.assertEqual(response.status_code, 400)

    def test_location_not_found(self):

        self.geocoder.geocode.side_effect = (
            LocationNotFoundError("Location not found.")
        )

        response = self.send_request()

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json()["error_code"],
            "LOCATION_NOT_FOUND"
        )

    def test_geocoding_api_failure(self):

        self.geocoder.geocode.side_effect = (
            GeocodingAPIError("Geocoding unavailable.")
        )

        response = self.send_request()

        self.assertEqual(response.status_code, 502)

        self.assertEqual(
            response.json()["error_code"],
            "GEOCODING_API_ERROR"
        )

    def test_routing_api_failure(self):

        self.routing.get_route.side_effect = (
            RoutingServiceError("Routing unavailable.")
        )

        response = self.send_request()

        self.assertEqual(response.status_code, 502)

        self.assertEqual(
            response.json()["error_code"],
            "ROUTING_API_ERROR"
        )

    def test_infeasible_fuel_plan(self):

        self.station_service.find_nearby_stations.return_value = []

        response = self.send_request()

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json()["error_code"],
            "INFEASIBLE_FUEL_PLAN"
        )

    def test_station_only_route_validation(self):

        response = self.send_request(
            location_mode="station_only"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(
            data["validation"]["road_range_validated"]
        )

        self.assertTrue(
            data["validation"]["detour_distance_included"]
        )

        self.assertEqual(
            data["route"]["distance_miles"], 810
        )

        self.assertAlmostEqual(
            data["fuel_optimization"]["total_fuel_cost_usd"],
            99.20
        )

        self.assertEqual(
            data["performance"]["routing_api_calls"], 2
        )

        self.routing.get_route_with_waypoints.assert_called_once()

    def test_cold_cache_api_call_tracking(self):

        response = self.send_request()

        self.assertEqual(response.status_code, 200)

        performance = response.json()["performance"]

        self.assertEqual(
            performance["geocoding_api_calls"], 2
        )

        self.assertEqual(
            performance["geocoding_cache_hits"], 0
        )

        self.assertEqual(
            performance["total_external_api_calls"], 3
        )

    def test_warm_cache_api_call_tracking(self):

        self.geocoder.geocode.side_effect = [
            self.start_coordinates,
            self.finish_coordinates
        ]

        response = self.send_request()

        self.assertEqual(response.status_code, 200)

        performance = response.json()["performance"]

        self.assertEqual(
            performance["geocoding_api_calls"], 0
        )

        self.assertEqual(
            performance["geocoding_cache_hits"], 2
        )

        self.assertEqual(
            performance["total_external_api_calls"], 1
        )

    def test_map_url_generation(self):

        response = self.send_request()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["map"]["url"],
            "http://testserver/media/maps/test-route.html"
        )

        self.assertEqual(
            data["map"]["format"],
            "interactive_html"
        )

        self.map_service.generate_map.assert_called_once()
