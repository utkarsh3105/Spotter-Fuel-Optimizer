
import requests
import time

ENDPOINTS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

query = """
[out:json][timeout:25];
nwr["amenity"="fuel"](around:8000,36.65,-95.22);
out center;
"""

for url in ENDPOINTS:

    print(f"\nTrying server: {url}")

    start_time = time.perf_counter()

    try:
        response = requests.post(
            url,
            data={"data": query},
            timeout=60,
            headers={
                "User-Agent": "SpotterFuelOptimizer/1.0"
            }
        )

        response.raise_for_status()

        data = response.json()
        stations = data.get("elements", [])

        print("OSM API connection successful")
        print("Fuel stations found:", len(stations))

        for station in stations[:10]:

            tags = station.get("tags", {})
            center = station.get("center", {})

            print({
                "osm_id": station.get("id"),
                "osm_type": station.get("type"),
                "name": tags.get("name", "Unknown"),
                "brand": tags.get("brand", "Unknown"),
                "latitude": station.get(
                    "lat", center.get("lat")
                ),
                "longitude": station.get(
                    "lon", center.get("lon")
                )
            })

        elapsed = time.perf_counter() - start_time

        print(f"Execution time: {elapsed:.2f} seconds")

        break

    except (requests.RequestException, ValueError) as error:

        print("Server failed:", error)
        time.sleep(5)

else:
    print("\nAll OSM endpoints failed.")
