
import re
import csv
import time
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel_optimizer.models import FuelStation


CANADIAN_STATES = {
    "AB", "BC", "MB", "NB", "NS",
    "ON", "QC", "SK", "YT"
}


def normalize_city(name, census=False):
    name = name.strip().casefold()

    if census:
        name = re.sub(
            r"\s+(city|town|village|borough|cdp|municipality)$",
            "",
            name
        )

    name = re.sub(r"[^\w\s]", "", name)

    return " ".join(name.split())


CENSUS_ALIASES = {
    ("boise city", "ID"): "boise",
    (
        "athensclarke county unified government balance",
        "GA"
    ): "athens",
    (
        "augustarichmond county consolidated government balance",
        "GA"
    ): "augusta",
}


class Command(BaseCommand):
    help = "Match and optionally save city coordinates"

    def add_arguments(self, parser):
        parser.add_argument(
            "--save",
            action="store_true",
            help="Save matched city coordinates to database"
        )

    def handle(self, *args, **options):

        start_time = time.perf_counter()

        file_path = (
            Path(settings.BASE_DIR)
            / "data"
            / "geography"
            / "2025_Gaz_place_national.txt"
        )

        if not file_path.exists():
            raise CommandError(
                "Geographical dataset not found."
            )

        city_lookup = defaultdict(set)

        with open(file_path, encoding="utf-8-sig") as file:
            reader = csv.DictReader(file, delimiter="|")

            for row in reader:

                state = row["USPS"].strip().upper()

                city = normalize_city(
                    row["NAME"],
                    census=True
                )

                coordinates = (
                    float(row["INTPTLAT"]),
                    float(row["INTPTLONG"])
                )

                city_lookup[(city, state)].add(coordinates)

                alias = CENSUS_ALIASES.get((city, state))

                if alias:
                    city_lookup[(alias, state)].add(
                        coordinates
                    )

        stations = FuelStation.objects.exclude(
            state__in=CANADIAN_STATES
        )

        matched = 0
        unmatched = 0
        ambiguous = 0

        stations_to_update = []
        unmatched_cities = set()

        for station in stations.iterator():

            key = (
                normalize_city(station.city),
                station.state.strip().upper()
            )

            coordinates = city_lookup.get(key, set())

            if len(coordinates) == 1:

                matched += 1

                latitude, longitude = next(iter(coordinates))

                station.city_latitude = latitude
                station.city_longitude = longitude

                if station.location_accuracy != "station":
                    station.coordinate_source = "us_census_2025"
                    station.location_accuracy = "city"

                stations_to_update.append(station)

            elif len(coordinates) > 1:
                ambiguous += 1

            else:
                unmatched += 1

                unmatched_cities.add(
                    (station.city, station.state)
                )

        total = matched + unmatched + ambiguous
        coverage = matched / total * 100 if total else 0

        self.stdout.write(
            self.style.SUCCESS("\nCITY MATCHING REPORT")
        )

        self.stdout.write(f"Total USA records: {total}")
        self.stdout.write(f"Matched records: {matched}")
        self.stdout.write(f"Unmatched records: {unmatched}")
        self.stdout.write(f"Ambiguous records: {ambiguous}")
        self.stdout.write(f"Match coverage: {coverage:.2f}%")

        if options["save"]:

            with transaction.atomic():

                FuelStation.objects.bulk_update(
                    stations_to_update,
                    [
                        "city_latitude",
                        "city_longitude",
                        "coordinate_source",
                        "location_accuracy"
                    ],
                    batch_size=500
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"\nSaved city coordinates: "
                    f"{len(stations_to_update)}"
                )
            )

        else:
            self.stdout.write(
                "\nDry run completed. No database changes made."
            )

        elapsed = time.perf_counter() - start_time

        self.stdout.write(
            f"Execution time: {elapsed:.2f} seconds"
        )
