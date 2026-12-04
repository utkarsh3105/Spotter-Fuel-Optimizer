import csv
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel_optimizer.models import FuelStation


class Command(BaseCommand):
    help = "Import fuel station records from the supplied CSV file."

    def handle(self, *args, **options):
        start_time = time.perf_counter()

        file_path = (
            Path(settings.BASE_DIR)
            / "data"
            / "fuel-prices-for-be-assessment.csv"
        )

        if not file_path.exists():
            raise CommandError(f"CSV file not found: {file_path}")

        required_columns = {
            "OPIS Truckstop ID",
            "Truckstop Name",
            "Address",
            "City",
            "State",
            "Rack ID",
            "Retail Price",
        }

        stations = []
        seen = set()
        duplicates = 0

        with file_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            missing = required_columns - set(reader.fieldnames or [])

            if missing:
                raise CommandError(f"Missing columns: {missing}")

            for line_number, row in enumerate(reader, start=2):
                try:
                    price = Decimal(row["Retail Price"].strip())

                    if not price.is_finite() or price <= 0:
                        raise ValueError("Invalid fuel price")

                    record = (
                        int(row["OPIS Truckstop ID"]),
                        row["Truckstop Name"].strip(),
                        row["Address"].strip(),
                        row["City"].strip(),
                        row["State"].strip().upper(),
                        int(row["Rack ID"]),
                        price,
                    )

                    if record in seen:
                        duplicates += 1
                        continue

                    seen.add(record)

                    station = FuelStation(
                        opis_id=record[0],
                        name=record[1],
                        address=record[2],
                        city=record[3],
                        state=record[4],
                        rack_id=record[5],
                        retail_price=record[6],
                    )

                    station.full_clean()
                    stations.append(station)

                except (ValueError, InvalidOperation) as exc:
                    raise CommandError(
                        f"Invalid data at CSV line {line_number}: {exc}"
                    ) from exc

        if not stations:
            raise CommandError("No valid fuel station records found.")

        with transaction.atomic():
            if FuelStation.objects.exists():
                raise CommandError(
                    "Fuel station data already exists. "
                    "Import cancelled to prevent duplicate records."
                )

            FuelStation.objects.bulk_create(
                stations,
                batch_size=1000,
            )

        elapsed = time.perf_counter() - start_time

        self.stdout.write(
            self.style.SUCCESS("Fuel station import completed.")
        )
        self.stdout.write(f"Imported records: {len(stations)}")
        self.stdout.write(f"Duplicate rows skipped: {duplicates}")
        self.stdout.write(f"Execution time: {elapsed:.2f} seconds")