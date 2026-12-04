
import io
import json
import math
import sys
import time
import zipfile
import subprocess

from pathlib import Path

import requests

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel_optimizer.models import FuelStation


class Command(BaseCommand):

    help = "Prepare fuel station and geographic datasets."

    CENSUS_URL = (
        "https://www2.census.gov/geo/docs/maps-data/"
        "data/gazetteer/2025_Gazetteer/"
        "2025_Gaz_place_national.zip"
    )

    OHIO_URL = (
        "https://download.geofabrik.de/"
        "north-america/us/ohio-latest.osm.pbf"
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--with-ohio",
            action="store_true",
            help="Prepare Ohio station-level OSM coordinates."
        )

    def handle(self, *args, **options):

        start_time = time.perf_counter()

        self.base_dir = Path(settings.BASE_DIR)
        self.data_dir = self.base_dir / "data"

        self.data_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.stdout.write(
            self.style.SUCCESS(
                "\nSPOTTER FUEL OPTIMIZER - DATASET SETUP"
            )
        )

        csv_path = (
            self.data_dir
            / "fuel-prices-for-be-assessment.csv"
        )

        if not csv_path.is_file():

            raise CommandError(
                "Assessment CSV is missing. "
                "Place fuel-prices-for-be-assessment.csv "
                "inside the data directory."
            )

        self.prepare_census_dataset()

        if FuelStation.objects.exists():

            self.stdout.write(
                "Fuel records already exist. "
                "Skipping CSV import."
            )

        else:

            call_command("import_fuel_stations")

        self.stdout.write(
            "\nMatching city coordinates..."
        )

        call_command(
            "match_city_coordinates",
            save=True
        )

        if options["with_ohio"]:

            self.prepare_ohio_dataset()

            call_command(
                "match_osm_stations",
                state="ohio",
                code="OH"
            )

            self.apply_ohio_matches()

        else:

            self.stdout.write(
                "\nOptional Ohio OSM setup skipped."
            )

        self.print_summary(start_time)

    def prepare_census_dataset(self):

        geography_dir = (
            self.data_dir / "geography"
        )

        geography_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        filename = "2025_Gaz_place_national.txt"

        target = geography_dir / filename

        if target.is_file() and target.stat().st_size > 0:

            self.stdout.write(
                "Census dataset already available."
            )

            return

        self.stdout.write(
            "Downloading US Census dataset..."
        )

        try:

            response = requests.get(
                self.CENSUS_URL,
                timeout=60
            )

            response.raise_for_status()

            with zipfile.ZipFile(
                io.BytesIO(response.content)
            ) as archive:

                member = next(
                    name
                    for name in archive.namelist()
                    if Path(name).name == filename
                )

                content = archive.read(member)

            temporary = target.with_suffix(".tmp")

            temporary.write_bytes(content)

            temporary.replace(target)

        except (
            requests.RequestException,
            zipfile.BadZipFile,
            StopIteration,
            OSError
        ) as error:

            raise CommandError(
                f"Census dataset preparation failed: {error}"
            ) from error

        self.stdout.write(
            self.style.SUCCESS(
                "Census dataset prepared."
            )
        )

    def prepare_ohio_dataset(self):

        osm_dir = self.data_dir / "osm"

        osm_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        json_path = (
            osm_dir / "ohio_fuel_stations.json"
        )

        pbf_path = osm_dir / "ohio.osm.pbf"

        if json_path.is_file() and json_path.stat().st_size > 0:

            self.stdout.write(
                "Ohio OSM JSON already available."
            )

            return

        if not pbf_path.is_file() or pbf_path.stat().st_size == 0:

            self.stdout.write(
                "Downloading Ohio OSM dataset. "
                "This may take several minutes..."
            )

            temporary = pbf_path.with_suffix(".part")

            try:

                with requests.get(
                    self.OHIO_URL,
                    stream=True,
                    timeout=(15, 120)
                ) as response:

                    response.raise_for_status()

                    with temporary.open("wb") as file:

                        for chunk in response.iter_content(
                            chunk_size=1024 * 1024
                        ):

                            if chunk:
                                file.write(chunk)

                temporary.replace(pbf_path)

            except (requests.RequestException, OSError) as error:

                temporary.unlink(missing_ok=True)

                raise CommandError(
                    f"Ohio download failed: {error}"
                ) from error

        self.stdout.write(
            "Extracting Ohio fuel stations..."
        )

        try:

            subprocess.run(
                [
                    sys.executable,
                    str(
                        self.base_dir
                        / "extract_osm_fuel.py"
                    ),
                    "--state",
                    "ohio",
                    "--code",
                    "OH"
                ],
                cwd=self.base_dir,
                check=True
            )

        except subprocess.CalledProcessError as error:

            raise CommandError(
                "Ohio OSM extraction failed."
            ) from error

        if not json_path.is_file():

            raise CommandError(
                "Expected Ohio JSON was not generated."
            )

    def apply_ohio_matches(self):

        report_path = (
            self.data_dir
            / "osm"
            / "ohio_matching_report.json"
        )

        report = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

        if report.get("state") != "OH":

            raise CommandError(
                "Unexpected OSM report state."
            )

        matches = report[
            "high_confidence_candidates"
        ]

        updates = []
        skipped = 0

        with transaction.atomic():

            for match in matches:

                if not (
                    match["number_match"]
                    and match["city_match"]
                ):

                    skipped += 1
                    continue

                latitude = float(match["latitude"])
                longitude = float(match["longitude"])

                if not (
                    math.isfinite(latitude)
                    and math.isfinite(longitude)
                    and -90 <= latitude <= 90
                    and -180 <= longitude <= 180
                ):

                    skipped += 1
                    continue

                station = FuelStation.objects.filter(
                    id=match["database_id"],
                    opis_id=match["opis_id"],
                    state="OH",
                    name=match["csv_name"],
                    address=match["csv_address"],
                    city=match["city"]
                ).first()

                if station is None:

                    skipped += 1
                    continue

                if station.location_accuracy == "station":

                    skipped += 1
                    continue

                station.latitude = latitude
                station.longitude = longitude

                station.coordinate_source = (
                    "osm_high_confidence"
                )

                station.location_accuracy = "station"

                updates.append(station)

            FuelStation.objects.bulk_update(
                updates,
                [
                    "latitude",
                    "longitude",
                    "coordinate_source",
                    "location_accuracy"
                ],
                batch_size=500
            )

        self.stdout.write(
            f"New station-level matches saved: {len(updates)}"
        )

        self.stdout.write(
            f"Existing or invalid matches skipped: {skipped}"
        )

    def print_summary(self, start_time):

        total = FuelStation.objects.count()

        city = FuelStation.objects.filter(
            location_accuracy="city"
        ).count()

        station = FuelStation.objects.filter(
            location_accuracy="station"
        ).count()

        unknown = FuelStation.objects.filter(
            location_accuracy="unknown"
        ).count()

        self.stdout.write(
            self.style.SUCCESS(
                "\nDATASET SETUP COMPLETED"
            )
        )

        self.stdout.write(
            f"Total fuel records: {total}"
        )

        self.stdout.write(
            f"City-level records: {city}"
        )

        self.stdout.write(
            f"Station-level records: {station}"
        )

        self.stdout.write(
            f"Unknown coordinates: {unknown}"
        )

        self.stdout.write(
            f"Execution time: "
            f"{time.perf_counter() - start_time:.2f} seconds"
        )
