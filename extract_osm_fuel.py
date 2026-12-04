
import argparse
import osmium
import json
import time
from pathlib import Path


class FuelStationHandler(osmium.SimpleHandler):

    def __init__(self, state_code):
        super().__init__()

        self.state_code = state_code.upper()
        self.stations = []

    def add_station(
        self, obj, latitude, longitude, osm_type
    ):

        self.stations.append({
            "osm_id": obj.id,
            "osm_type": osm_type,
            "name": obj.tags.get("name", ""),
            "brand": obj.tags.get("brand", ""),
            "operator": obj.tags.get("operator", ""),
            "ref": obj.tags.get("ref", ""),
            "brand_ref": obj.tags.get("brand:ref", ""),
            "operator_ref": obj.tags.get("operator:ref", ""),
            "latitude": latitude,
            "longitude": longitude,
            "city": obj.tags.get("addr:city", ""),
            "street": obj.tags.get("addr:street", ""),
            "house_number": obj.tags.get(
                "addr:housenumber", ""
            ),
            "postcode": obj.tags.get("addr:postcode", ""),
            "state": self.state_code,
            "diesel": obj.tags.get("fuel:diesel", ""),
            "hgv": obj.tags.get("hgv", ""),
            "website": obj.tags.get("website", "")
        })

    def node(self, node):

        if node.tags.get("amenity") != "fuel":
            return

        if node.location.valid():

            self.add_station(
                node,
                node.location.lat,
                node.location.lon,
                "node"
            )

    def way(self, way):

        if way.tags.get("amenity") != "fuel":
            return

        coordinates = [
            (node.lat, node.lon)
            for node in way.nodes
            if node.location.valid()
        ]

        if not coordinates:
            return

        latitude = sum(
            point[0] for point in coordinates
        ) / len(coordinates)

        longitude = sum(
            point[1] for point in coordinates
        ) / len(coordinates)

        self.add_station(
            way,
            latitude,
            longitude,
            "way"
        )


def main():

    parser = argparse.ArgumentParser(
        description="Extract fuel stations from OSM datasets."
    )

    parser.add_argument(
        "--state",
        required=True,
        help="State filename, for example ohio"
    )

    parser.add_argument(
        "--code",
        required=True,
        help="Two-letter state code, for example OH"
    )

    args = parser.parse_args()

    state_name = args.state.lower().strip()
    state_code = args.code.upper().strip()

    if len(state_code) != 2 or not state_code.isalpha():
        parser.error("Invalid state code.")

    start_time = time.perf_counter()

    input_file = Path(
        f"data/osm/{state_name}.osm.pbf"
    )

    output_file = Path(
        f"data/osm/{state_name}_fuel_stations.json"
    )

    if not input_file.exists():
        raise SystemExit(
            f"OSM dataset not found: {input_file}"
        )

    print(f"Processing {state_name.title()} OSM dataset...")

    handler = FuelStationHandler(state_code)

    handler.apply_file(
        str(input_file),
        locations=True,
        idx="flex_mem"
    )

    with open(
        output_file, "w", encoding="utf-8"
    ) as file:

        json.dump(
            handler.stations,
            file,
            indent=2,
            ensure_ascii=False
        )

    named_stations = sum(
        1 for station in handler.stations
        if station["name"] or station["brand"]
    )

    stations_with_ref = sum(
        1 for station in handler.stations
        if (
            station["ref"]
            or station["brand_ref"]
            or station["operator_ref"]
        )
    )

    print("\nOSM EXTRACTION REPORT")
    print("State:", state_code)
    print("Total fuel objects:", len(handler.stations))
    print("Named fuel objects:", named_stations)
    print("Objects with reference numbers:", stations_with_ref)
    print("Output file:", output_file)

    print(
        "Output size:",
        round(output_file.stat().st_size / 1024, 2),
        "KB"
    )

    print(
        f"Execution time: "
        f"{time.perf_counter() - start_time:.2f} seconds"
    )

    print("\nSample fuel stations:")

    for station in handler.stations[:5]:
        print(station)


if __name__ == "__main__":
    main()
