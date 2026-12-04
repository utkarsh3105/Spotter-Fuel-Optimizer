
import json
import math
import re
import time

from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from fuel_optimizer.models import FuelStation


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def store_number(value):
    match = re.search(r"#\s*(\d+)\b", value)
    return match.group(1) if match else None


def normalize_brand(value):
    value = re.sub(r"#\s*\d+", "", value)
    return normalize(value)


def osm_store_numbers(osm):
    numbers = set()

    for field in ("ref", "brand_ref", "operator_ref"):
        value = osm.get(field, "").strip()

        if value.isdigit():
            numbers.add(value)

    number = store_number(osm.get("name", ""))

    if number:
        numbers.add(number)

    return numbers


def distance_miles(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 3958.76 * 2 * math.asin(
        math.sqrt(min(1.0, max(0.0, a)))
    )


class Command(BaseCommand):

    help = "Conservative OSM station matching dry run"

    def add_arguments(self, parser):
        parser.add_argument("--state", required=True)
        parser.add_argument("--code", required=True)

    def handle(self, *args, **options):

        start_time = time.perf_counter()

        state_name = options["state"].lower()
        state_code = options["code"].upper()

        file_path = (
            Path(settings.BASE_DIR)
            / "data"
            / "osm"
            / f"{state_name}_fuel_stations.json"
        )

        if not file_path.exists():
            raise CommandError(
                f"OSM JSON not found: {file_path}"
            )

        osm_stations = json.loads(
            file_path.read_text(encoding="utf-8")
        )

        brand_index = defaultdict(list)

        for osm in osm_stations:

            if osm.get("state") != state_code:
                continue

            brands = {
                normalize_brand(osm.get(field, ""))
                for field in ("name", "brand", "operator")
            }

            for brand in brands:
                if brand:
                    brand_index[brand].append(osm)

        stations = FuelStation.objects.filter(
            state=state_code
        )

        total = stations.count()

        proposed = []
        review = []
        unmatched = []
        missing_city = []

        for station in stations.iterator():

            if (
                station.city_latitude is None
                or station.city_longitude is None
            ):
                missing_city.append(station.id)
                continue

            brand = normalize_brand(station.name)
            number = store_number(station.name)

            candidates = []

            for osm in brand_index.get(brand, []):

                distance = distance_miles(
                    station.city_latitude,
                    station.city_longitude,
                    osm["latitude"],
                    osm["longitude"]
                )

                if distance > 15:
                    continue

                osm_numbers = osm_store_numbers(osm)

                if (
                    number
                    and osm_numbers
                    and number not in osm_numbers
                ):
                    continue

                number_match = bool(
                    number
                    and osm_numbers == {number}
                )

                city_match = bool(
                    osm.get("city")
                    and normalize(station.city)
                    == normalize(osm["city"])
                )

                candidates.append({
                    "database_id": station.id,
                    "opis_id": station.opis_id,
                    "csv_name": station.name,
                    "csv_address": station.address,
                    "city": station.city,
                    "osm_name": osm.get("name", ""),
                    "osm_id": osm["osm_id"],
                    "osm_type": osm["osm_type"],
                    "osm_city": osm.get("city", ""),
                    "osm_street": osm.get("street", ""),
                    "osm_house_number": osm.get(
                        "house_number", ""
                    ),
                    "latitude": osm["latitude"],
                    "longitude": osm["longitude"],
                    "distance_miles": round(distance, 3),
                    "number_match": number_match,
                    "city_match": city_match
                })

            if not candidates:
                unmatched.append(station.id)
                continue

            strong = [
                candidate
                for candidate in candidates
                if candidate["number_match"]
                and candidate["city_match"]
            ]

            if len(strong) == 1:
                proposed.append(strong[0])

            else:
                candidates.sort(
                    key=lambda item: (
                        not item["number_match"],
                        not item["city_match"],
                        item["distance_miles"]
                    )
                )

                review.append(candidates[0])

        object_groups = defaultdict(list)

        for candidate in proposed:

            key = (
                candidate["osm_type"],
                candidate["osm_id"]
            )

            object_groups[key].append(candidate)

        reliable = []
        conflicts = []

        for group in object_groups.values():

            identities = {
                (
                    item["opis_id"],
                    normalize(item["csv_address"])
                )
                for item in group
            }

            if len(identities) == 1:
                reliable.extend(group)
            else:
                conflicts.extend(group)

        report = {
            "state": state_code,
            "total_records": total,
            "osm_objects": len(osm_stations),
            "high_confidence_candidates": reliable,
            "manual_review": review,
            "conflicts": conflicts,
            "unmatched_ids": unmatched,
            "missing_city_ids": missing_city
        }

        output_file = (
            file_path.parent
            / f"{state_name}_matching_report.json"
        )

        output_file.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        print("\nIMPROVED OSM MATCHING REPORT")
        print("State:", state_code)
        print("Total database records:", total)
        print("OSM objects:", len(osm_stations))
        print("High-confidence candidates:", len(reliable))
        print("Manual review:", len(review))
        print("Conflicting matches:", len(conflicts))
        print("Unmatched:", len(unmatched))
        print("Missing city coordinates:", len(missing_city))

        print("\nHIGH-CONFIDENCE SAMPLES")

        for candidate in reliable[:10]:
            print(candidate)

        print("\nMANUAL REVIEW SAMPLES")

        for candidate in review[:5]:
            print(candidate)

        print("\nReport saved:", output_file)

        print(
            f"Execution time: "
            f"{time.perf_counter() - start_time:.3f} seconds"
        )

        print("No database changes made.")
