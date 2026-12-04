
import os
import time
import requests

from dotenv import load_dotenv

load_dotenv(override=True)

API_KEY = os.getenv("ORS_API_KEY")

if not API_KEY:
    print("API key missing in .env file")
    raise SystemExit(1)

API_KEY = API_KEY.strip()

URL = (
    "https://api.heigit.org"
    "/openrouteservice/v2/directions/driving-car/geojson"
)

headers = {
    "Authorization": API_KEY,
    "Content-Type": "application/json"
}

payload = {
    "coordinates": [
        [-74.0060, 40.7128],
        [-87.6298, 41.8781]
    ]
}

start_time = time.perf_counter()

try:

    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=30
    )

    print("HTTP Status:", response.status_code)

    if not response.ok:
        print(
            "Server response:",
            response.text.replace(API_KEY, "[REDACTED]")
        )

    response.raise_for_status()

    data = response.json()

    route = data["features"][0]

    summary = route["properties"]["summary"]

    distance_miles = summary["distance"] / 1609.344

    duration_hours = summary["duration"] / 3600

    coordinates = route["geometry"]["coordinates"]

    fuel_required = distance_miles / 10

    print("\nROUTING API TEST REPORT")
    print("API connection: Successful")
    print("Start: New York, NY")
    print("Destination: Chicago, IL")
    print(f"Distance: {distance_miles:.2f} miles")
    print(f"Duration: {duration_hours:.2f} hours")
    print(f"Route coordinates: {len(coordinates)}")
    print(f"Fuel required: {fuel_required:.2f} gallons")
    print("Vehicle range: 500 miles")
    print("Routing API calls: 1")

    print(
        f"Execution time: "
        f"{time.perf_counter() - start_time:.2f} seconds"
    )

except requests.RequestException as error:

    print("Routing API failed:", error)

except (KeyError, IndexError, ValueError) as error:

    print("Unexpected API response:", error)
