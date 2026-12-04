
# Spotter Fuel Optimizer

A Django REST API for fuel-cost optimization and route planning across the United States.

The application combines road routing, fuel price data, geographic station matching, and a greedy fuel optimization algorithm to generate cost-effective refueling plans under vehicle range constraints.

## Key Features

- USA-based origin and destination geocoding
- Road route generation using OpenRouteService
- Fuel station discovery along the route
- Cost-effective refueling recommendations
- Maximum vehicle range enforcement
- Configurable initial fuel level
- Station-level and estimated location modes
- Road-segment fuel balance validation
- Interactive route maps with fuel stop markers
- Geocoding cache and API call tracking
- Automated dataset preparation
- 61 automated tests

## Vehicle Constraints

| Parameter | Value |
|---|---|
| Maximum vehicle range | 500 miles |
| Fuel efficiency | 10 MPG |
| Fuel tank capacity | 50 gallons |
| Default initial fuel | 50 gallons |
| Currency | USD |
| Distance unit | Miles |

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.13 |
| Backend | Django 6.1.4 |
| REST API | Django REST Framework |
| Database | SQLite |
| Routing | OpenRouteService |
| Geocoding | Pelias |
| Geographic processing | Shapely |
| Map visualization | Folium |
| OSM processing | PyOsmium |
| Configuration | Python dotenv |
| Testing | Django Test Framework |

## System Architecture

```mermaid
flowchart TD
    A[Client / Postman] --> B[Django REST API]
    B --> C[Request Validation]
    C --> D[Geocoding Service]
    D --> E[Geocoding Cache]
    D --> F[Routing Service]
    F --> G[Station Discovery]
    H[(Fuel Station Database)] --> G
    G --> I[Fuel Optimization Engine]
    I --> J{Location Mode}
    J -->|Estimated| L[Map Generation]
    J -->|Station Only| K[Road Segment Validation]
    K --> L
    L --> M[JSON Response and Interactive Map]
```

## Project Structure

```text
Spotter-Fuel-Optimizer/
├── config/
├── data/
├── fuel_optimizer/
│   ├── management/
│   │   └── commands/
│   │       ├── import_fuel_stations.py
│   │       ├── match_city_coordinates.py
│   │       ├── match_osm_stations.py
│   │       └── setup_dataset.py
│   ├── migrations/
│   ├── services/
│   │   ├── geocoding_service.py
│   │   ├── routing_service.py
│   │   ├── station_service.py
│   │   ├── optimization_service.py
│   │   ├── validation_service.py
│   │   └── map_service.py
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
├── media/
├── extract_osm_fuel.py
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## Installation

### 1. Clone the repository

Clone this repository using its GitHub URL and open the project directory.

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Obtain a free OpenRouteService API key:

https://openrouteservice.org/

Create a `.env` file in the project root using `.env.example` as a reference.

```env
ORS_API_KEY=your_openrouteservice_api_key_here
DJANGO_SECRET_KEY=your_django_secret_key_here
DJANGO_DEBUG=True
```

Replace the ORS API key placeholder with your actual API key.

Generate and automatically save a secure Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; from dotenv import set_key; set_key('.env', 'DJANGO_SECRET_KEY', get_random_secret_key())"
```

| Environment Variable | Description |
|---|---|
| ORS_API_KEY | OpenRouteService API authentication key |
| DJANGO_SECRET_KEY | Django cryptographic secret key |
| DJANGO_DEBUG | Enables local development and map serving |

### Security Notes

- Never commit actual API keys or secret keys.
- The `.env` file is excluded from Git.
- The `.env.example` file contains placeholders only.
- Django secret keys are loaded from environment variables.
- Allowed hosts are restricted to localhost and 127.0.0.1.
- Debug mode is enabled for local demonstration only.
- Production deployment requires additional security configuration.



### 5. Prepare the assessment dataset

Create a `data` directory and place the original assessment CSV inside it.

```text
data/fuel-prices-for-be-assessment.csv
```

The supplied assessment CSV is intentionally excluded from version control because redistribution permission has not been established.

### 6. Apply database migrations

```bash
python manage.py migrate
```

### 7. Prepare geographic data

Basic setup:

```bash
python manage.py setup_dataset
```

Extended setup with Ohio station-level matching:

```bash
python manage.py setup_dataset --with-ohio
```

The setup command:

- Imports fuel prices from the assessment CSV.
- Prevents duplicate imports.
- Downloads the US Census geographic dataset when missing.
- Matches city-level coordinates.
- Optionally downloads and processes Ohio OSM data.
- Saves high-confidence station matches.
- Preserves existing station-level coordinates.

The optional Ohio download is approximately 329 MB for the snapshot used during development. Download and extraction times depend on network speed and hardware.

### 8. Start the development server

```bash
python manage.py runserver
```

Base URL:

```text
http://127.0.0.1:8000
```

## API Documentation

### Optimize Route

**Method:** POST

**Endpoint:**

```text
/api/optimize-route/
```

**Content-Type:** application/json

### Request Parameters

| Field | Type | Required | Description |
|---|---|---|---|
| start | String | Yes | USA origin |
| finish | String | Yes | USA destination |
| initial_fuel_gallons | Number | No | Initial fuel between 0 and 50 |
| location_mode | String | No | estimated or station_only |

### Example 1: Estimated Route

```json
{
    "start": "New York, NY",
    "finish": "Chicago, IL",
    "initial_fuel_gallons": 50,
    "location_mode": "estimated"
}
```

### Example 2: Station-Level Route

```json
{
    "start": "New York, NY",
    "finish": "Chicago, IL",
    "initial_fuel_gallons": 50,
    "location_mode": "station_only"
}
```

### Example 3: Ohio Route

```json
{
    "start": "Cleveland, OH",
    "finish": "Columbus, OH",
    "initial_fuel_gallons": 50,
    "location_mode": "station_only"
}
```

### Response Structure

Successful responses contain:

| Section | Description |
|---|---|
| success | Request status |
| location_mode | Selected location mode |
| start | Origin and coordinates |
| finish | Destination and coordinates |
| route | Distance, duration, geometry and segments |
| fuel_optimization | Fuel consumption, purchases, costs and stops |
| validation | Road range and detour validation status |
| map | Interactive HTML map URL |
| station_summary | Candidate station statistics |
| performance | Processing times and API call statistics |
| warnings | Accuracy and estimation limitations |

### Error Handling

| HTTP Status | Description |
|---|---|
| 200 | Successful optimization |
| 400 | Invalid request parameters |
| 405 | Unsupported HTTP method |
| 422 | Location not found or infeasible fuel plan |
| 502 | External geocoding or routing failure |

## Fuel Optimization Algorithm

The application uses a greedy fixed-route fuel purchasing strategy.

### Core Logic

1. Obtain the road route between the origin and destination.
2. Find candidate fuel stations near the route.
3. Project candidate stations onto the route.
4. Sort stations by distance along the route.
5. Search for a cheaper station within the maximum vehicle range.
6. Purchase enough fuel to reach a cheaper reachable station when available.
7. Otherwise, purchase fuel up to the tank capacity or remaining trip requirement.
8. Track fuel consumption, remaining fuel and purchase costs.
9. Reject infeasible plans when the available fuel cannot cover a required segment.

### Fuel Calculations

```text
Tank Capacity = Maximum Range / Fuel Efficiency

Fuel Required = Route Distance / Fuel Efficiency

Fuel Stop Cost = Gallons Purchased × Price Per Gallon

Total Fuel Cost = Sum of Fuel Stop Costs
```

The reported total fuel cost represents fuel purchased during the trip. The acquisition cost of fuel already in the tank is excluded.

### Optimization Scope

The greedy strategy optimizes fuel purchasing along the selected route and available candidate stations.

It does not guarantee a globally optimal solution across every possible road route, station combination or detour.

## Location Accuracy Modes

### Estimated Mode

This is the default mode.

- Uses station-level coordinates when available.
- Falls back to US Census city-level coordinates.
- Estimates station positions along the route.
- Does not include actual station detour distances.
- Provides broader geographic coverage.

City-level coordinates are approximate and must not be interpreted as exact fuel station locations.

### Station-Only Mode

- Uses only station-level coordinate matches.
- Requests an additional route through selected fuel stops when required.
- Recalculates fuel purchases using road-segment distances.
- Validates vehicle range and available fuel.
- Rejects infeasible plans.

Station-level matches are derived from conservative OSM matching rules and have not been independently verified.

Current station-level coverage is limited to matched Ohio records.

## Interactive Route Map

The API generates an interactive HTML map containing:

- Origin and destination markers
- Road route visualization
- Numbered fuel stop markers
- Station price and fuel purchase information
- Estimated total fuel cost
- Route distance and travel duration
- Location accuracy indicators
- Road range validation status
- Expandable station information
- Map legend and fullscreen controls

Open the URL returned in `map.url` in a web browser.

Generated maps are stored locally in:

```text
media/maps/
```

## Dataset Statistics

Development dataset results:

| Metric | Count |
|---|---:|
| Imported fuel records | 8,125 |
| Duplicate CSV rows skipped | 26 |
| USA records | 7,505 |
| Canadian records | 620 |
| USA records matched to Census cities | 6,951 |
| City-level records | 6,922 |
| Station-level records | 29 |
| Unknown coordinate records | 1,174 |
| USA city matching coverage | 92.62% |

Unknown coordinate records include the excluded Canadian records.

The Ohio matching process produced 29 high-confidence matches with zero detected identity conflicts in the development snapshot.

## Performance

The application reduces external API usage through:

- In-memory geocoding caching
- Normalized location inputs
- Local fuel station database
- Geographic bounding-box filtering
- Local route projection
- Local fuel optimization
- Conditional waypoint routing

### External API Calls

| Scenario | Geocoding | Routing | Total |
|---|---:|---:|---:|
| Estimated, cold cache | 2 | 1 | 3 |
| Estimated, warm cache | 0 | 1 | 1 |
| Station-only with stops, cold cache | 2 | 2 | 4 |
| Station-only with stops, warm cache | 0 | 2 | 2 |

Station-only requests without refueling stops do not require the additional waypoint routing call.

### Observed Development Benchmark

Repeated New York to Chicago estimated-mode request:

| Metric | Observed Time |
|---|---:|
| Geocoding | 0.0000 s, rounded |
| Routing | 1.108 s |
| Station search | 0.327 s |
| Fuel optimization | 0.000724 s |
| Map generation | 0.1901 s |
| Total processing | 1.6293 s |
| External API calls | 1 |

These measurements are individual local development observations, not guaranteed production latency.

## Automated Testing

Run the automated test suite:

```bash
python manage.py test fuel_optimizer -v 2
```

### Test Coverage Areas

| Test Category | Tests |
|---|---:|
| Fuel optimization | 13 |
| Serializer validation | 13 |
| Geocoding and caching | 12 |
| Road range validation | 11 |
| API integration | 12 |
| Total | 61 |

Latest observed result:

```text
Found 61 test(s).
System check identified no issues.
Ran 61 tests in 0.173s
OK
```

External services and selected application dependencies are mocked in automated integration tests.

Live API requests, interactive map rendering and fresh SQLite dataset preparation were also tested separately during development.

The fresh database setup reproduced all 8,125 records and 29 station-level matches in 8.24 seconds using existing geographic datasets.

## Data Sources

- Fuel prices: Original Spotter assessment CSV
- Routing: OpenRouteService
- Geocoding: Pelias
- City coordinates: US Census Bureau 2025 Gazetteer Files
- Station coordinates: OpenStreetMap data distributed by Geofabrik
- Map visualization: Folium and Leaflet
- Map tiles: OpenTopoMap

References:

- https://openrouteservice.org/
- https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html
- https://www.openstreetmap.org/copyright
- https://download.geofabrik.de/
- https://opentopomap.org/

OpenStreetMap data is available under the Open Database License (ODbL). Geographic data and map attribution belong to their respective contributors and providers.

## Assumptions and Limitations

- The vehicle starts with a full tank unless otherwise specified.
- Fuel efficiency remains constant at 10 MPG.
- Fuel prices are taken from the supplied dataset rather than a live price feed.
- City-level coordinates provide approximate station locations.
- Station-level coverage is currently limited to matched Ohio records.
- Station availability and fuel availability are not independently verified.
- Estimated-mode fuel calculations exclude station detours.
- Station-only mode validates selected stops but does not search every alternative route when validation fails.
- Cold-cache station-only requests with refueling may require four external API calls.
- The geocoding cache is local to the application process.
- Updated OSM snapshots may produce different matching results.
- Fresh geographic downloads have not been tested as one complete clean-install workflow.
- The application is configured for local development and demonstration, not production deployment.
- Generated plans are estimates and are not independently verified travel itineraries.

## Future Improvements

- Nationwide station-level geocoding
- Alternative route and detour-aware optimization
- Persistent geocoding cache
- Live fuel price integration
- Database-backed geographic integration tests
- PostGIS-based spatial indexing
- Production deployment and monitoring

## Author

Utkarsh Gupta

Backend Engineering Assessment Project for Spotter.
