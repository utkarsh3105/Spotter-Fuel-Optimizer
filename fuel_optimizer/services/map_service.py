
import uuid
from pathlib import Path
from html import escape

import folium

from django.conf import settings
from folium.plugins import Fullscreen, MousePosition


class MapService:

    def __init__(self):

        self.map_directory = (
            Path(settings.BASE_DIR) / "media" / "maps"
        )

        self.map_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    def generate_map(
        self,
        start,
        finish,
        start_coordinates,
        finish_coordinates,
        route,
        plan
    ):

        route_points = [
            [latitude, longitude]
            for longitude, latitude in route["coordinates"]
        ]

        start_point = [
            start_coordinates[1],
            start_coordinates[0]
        ]

        finish_point = [
            finish_coordinates[1],
            finish_coordinates[0]
        ]

        route_map = folium.Map(
            location=start_point,
            zoom_start=6,
            tiles=None,
            control_scale=True,
            prefer_canvas=True
        )

        folium.TileLayer(
            tiles="https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
            attr=(
                "Map data: &copy; OpenStreetMap contributors, "
                "SRTM | Map style: &copy; OpenTopoMap (CC-BY-SA)"
            ),
            name="OpenTopoMap",
            max_zoom=17
        ).add_to(route_map)

        # Road route outline.
        folium.PolyLine(
            route_points,
            color="#ffffff",
            weight=8,
            opacity=0.9
        ).add_to(route_map)

        # Main road route.
        folium.PolyLine(
            route_points,
            color="#2563eb",
            weight=5,
            opacity=0.95,
            tooltip=(
                f"Route: {route['distance_miles']:.2f} miles"
            )
        ).add_to(route_map)

        # Start marker.
        folium.Marker(
            location=start_point,
            tooltip=f"Start: {escape(start)}",
            popup=f"<b>Start:</b> {escape(start)}",
            icon=folium.Icon(
                color="green",
                icon="play",
                prefix="fa"
            )
        ).add_to(route_map)

        # Destination marker.
        folium.Marker(
            location=finish_point,
            tooltip=f"Destination: {escape(finish)}",
            popup=f"<b>Destination:</b> {escape(finish)}",
            icon=folium.Icon(
                color="red",
                icon="flag-checkered",
                prefix="fa"
            )
        ).add_to(route_map)

        # Fuel stop markers.
        for index, station in enumerate(
            plan["fuel_stops"],
            start=1
        ):

            accuracy = station["location_accuracy"]

            marker_color = (
                "#ea580c"
                if accuracy == "city"
                else "#2563eb"
            )

            accuracy_label = (
                "Approximate city location"
                if accuracy == "city"
                else "Station-level OSM match"
            )

            purchase = station["gallons_to_purchase"]

            stop_label = (
                "Fuel Stop"
                if purchase > 0
                else "Route Waypoint"
            )

            marker_html = f"""
            <div style="
                background:{marker_color};
                color:white;
                width:34px;
                height:34px;
                border:3px solid white;
                border-radius:50%;
                display:flex;
                align-items:center;
                justify-content:center;
                font-family:Arial,sans-serif;
                font-size:14px;
                font-weight:700;
                box-shadow:0 3px 10px rgba(0,0,0,0.35);
            ">
                {index}
            </div>
            """

            popup_html = f"""
            <div style="
                width:260px;
                font-family:Arial,sans-serif;
                color:#1e293b;
            ">

                <div style="
                    background:{marker_color};
                    color:white;
                    padding:10px;
                    border-radius:8px;
                    font-weight:700;
                ">
                    {stop_label} {index}
                </div>

                <h4 style="margin-bottom:5px;">
                    {escape(station['name'])}
                </h4>

                <div style="color:#64748b;">
                    {escape(station['address'])}<br>
                    {escape(station['city'])},
                    {escape(station['state'])}
                </div>

                <hr>

                <b>Price:</b>
                ${station['price_per_gallon']:.3f}/gal<br>

                <b>Fuel before stop:</b>
                {station['fuel_before_gallons']:.2f} gal<br>

                <b>Fuel purchase:</b>
                {purchase:.3f} gal<br>

                <b>Fuel after stop:</b>
                {station['fuel_after_gallons']:.2f} gal<br>

                <b>Route position:</b>
                {station['distance_along_route_miles']:.2f} mi

                <div style="
                    background:#f0fdf4;
                    padding:12px;
                    margin-top:12px;
                    border-radius:8px;
                ">
                    Estimated purchase cost
                    <h2 style="
                        margin:4px 0;
                        color:#15803d;
                    ">
                        ${station['stop_cost_usd']:.2f}
                    </h2>
                </div>

                <p style="
                    color:{marker_color};
                    font-size:11px;
                    font-weight:700;
                ">
                    {accuracy_label}
                </p>

                <small style="color:#64748b;">
                    Station identity and availability
                    are not independently verified.
                </small>

            </div>
            """

            folium.Marker(
                location=[
                    station["latitude"],
                    station["longitude"]
                ],
                tooltip=(
                    f"{stop_label} {index}: "
                    f"{escape(station['name'])}"
                ),
                popup=folium.Popup(
                    popup_html,
                    max_width=320
                ),
                icon=folium.DivIcon(
                    html=marker_html,
                    icon_size=(34, 34),
                    icon_anchor=(17, 17)
                )
            ).add_to(route_map)

        # Dynamic validation status.
        range_validated = (
            plan.get("range_validation_passed") is True
        )

        validation_label = (
            "Road range validated"
            if range_validated
            else "Estimated route plan"
        )

        validation_color = (
            "#15803d"
            if range_validated
            else "#b45309"
        )

        validation_background = (
            "#dcfce7"
            if range_validated
            else "#fef3c7"
        )

        detour_message = (
            "Road detours included."
            if plan.get("detour_distance_included")
            else "Additional station detours not included."
        )

        purchase_count = sum(
            station["gallons_to_purchase"] > 0
            for station in plan["fuel_stops"]
        )

        approximate_count = sum(
            station["location_accuracy"] == "city"
            for station in plan["fuel_stops"]
        )

        # Responsive trip summary styling.
        style_html = """
        <style>

        .spotter-panel {
            position: fixed;
            top: 12px;
            right: 12px;
            width: 310px;
            max-width: calc(100vw - 24px);
            z-index: 999;
            background: white;
            border-radius: 14px;
            box-shadow: 0 6px 25px rgba(0,0,0,0.22);
            font-family: Arial, sans-serif;
            color: #1e293b;
            overflow: hidden;
            box-sizing: border-box;
        }

        .spotter-header {
            background: #0f172a;
            color: white;
            padding: 16px;
            cursor: pointer;
        }

        .spotter-body {
            padding: 16px;
            max-height: 72vh;
            overflow-y: auto;
        }

        .spotter-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            margin-top: 12px;
        }

        .spotter-stat {
            background: #f1f5f9;
            padding: 10px;
            border-radius: 8px;
        }

        .spotter-label {
            font-size: 11px;
            color: #64748b;
        }

        .spotter-value {
            font-size: 18px;
            font-weight: 700;
            margin-top: 4px;
        }

        .spotter-legend {
            position: fixed;
            bottom: 40px;
            left: 12px;
            z-index: 999;
            background: white;
            padding: 12px;
            border-radius: 10px;
            box-shadow: 0 3px 12px rgba(0,0,0,0.2);
            font-family: Arial, sans-serif;
            font-size: 11px;
            color: #334155;
        }

        @media (max-width: 600px) {

            .spotter-panel {
                width: 250px;
            }

            .spotter-body {
                max-height: 45vh;
            }

            .spotter-value {
                font-size: 15px;
            }

            .spotter-legend {
                font-size: 10px;
                padding: 8px;
            }
        }

        </style>
        """

        route_map.get_root().header.add_child(
            folium.Element(style_html)
        )

        # Collapsible trip summary.
        summary_html = f"""
        <details class="spotter-panel" open>

            <summary class="spotter-header">

                <span style="
                    font-size:10px;
                    color:#93c5fd;
                    letter-spacing:2px;
                ">
                    SPOTTER
                </span>

                <div style="
                    font-size:20px;
                    font-weight:700;
                    margin-top:5px;
                ">
                    Fuel Optimizer
                </div>

                <small style="color:#cbd5e1;">
                    Route planning and fuel cost analysis
                </small>

            </summary>

            <div class="spotter-body">

                <div style="
                    background:{validation_background};
                    color:{validation_color};
                    padding:8px;
                    border-radius:6px;
                    font-size:11px;
                    font-weight:700;
                    text-align:center;
                ">
                    {validation_label}
                </div>

                <div style="margin-top:15px;">

                    <small style="color:#16a34a;">
                        START
                    </small>

                    <div style="font-weight:700;">
                        {escape(start)}
                    </div>

                    <div style="
                        border-left:2px dashed #cbd5e1;
                        height:18px;
                        margin:5px;
                    "></div>

                    <small style="color:#dc2626;">
                        DESTINATION
                    </small>

                    <div style="font-weight:700;">
                        {escape(finish)}
                    </div>

                </div>

                <div class="spotter-grid">

                    <div class="spotter-stat">
                        <div class="spotter-label">Distance</div>
                        <div class="spotter-value">
                            {plan['route_distance_miles']:.1f} mi
                        </div>
                    </div>

                    <div class="spotter-stat">
                        <div class="spotter-label">Drive time</div>
                        <div class="spotter-value">
                            {route['duration_hours']:.1f} hr
                        </div>
                    </div>

                    <div class="spotter-stat">
                        <div class="spotter-label">Fuel consumed</div>
                        <div class="spotter-value">
                            {plan['total_fuel_required_gallons']:.1f} gal
                        </div>
                    </div>

                    <div class="spotter-stat">
                        <div class="spotter-label">Fuel purchased</div>
                        <div class="spotter-value">
                            {plan['total_fuel_purchased_gallons']:.1f} gal
                        </div>
                    </div>

                    <div class="spotter-stat">
                        <div class="spotter-label">Refueling stops</div>
                        <div class="spotter-value">
                            {purchase_count}
                        </div>
                    </div>

                    <div class="spotter-stat">
                        <div class="spotter-label">Vehicle range</div>
                        <div class="spotter-value">500 mi</div>
                    </div>

                </div>

                <div style="
                    background:#f0fdf4;
                    border:1px solid #bbf7d0;
                    border-radius:10px;
                    padding:15px;
                    margin-top:14px;
                ">

                    <div style="
                        color:#15803d;
                        font-size:12px;
                    ">
                        ESTIMATED FUEL PURCHASE COST
                    </div>

                    <div style="
                        font-size:34px;
                        font-weight:800;
                        color:#15803d;
                    ">
                        ${plan['total_fuel_cost_usd']:.2f}
                    </div>

                    <small style="color:#64748b;">
                        Based on supplied fuel price dataset
                    </small>

                </div>

                <div style="
                    font-size:11px;
                    color:#64748b;
                    line-height:1.6;
                    margin-top:12px;
                ">
                    {detour_message}<br>
                    Approximate stop locations: {approximate_count}<br>
                    Initial fuel cost is excluded.<br>
                    Station matches are not independently verified.
                </div>

            </div>

        </details>
        """

        legend_html = """
        <details class="spotter-legend" open>

            <summary style="
                font-weight:700;
                cursor:pointer;
                margin-bottom:6px;
            ">
                Map Legend
            </summary>

            <div style="line-height:1.9;">

                <span style="color:#16a34a;">&#9679;</span>
                Starting location<br>

                <span style="color:#dc2626;">&#9679;</span>
                Destination<br>

                <span style="color:#2563eb;">&#9679;</span>
                Station-level match<br>

                <span style="color:#ea580c;">&#9679;</span>
                Approximate location<br>

                <span style="color:#2563eb;">&#9473;</span>
                Planned road route

            </div>

        </details>
        """

        route_map.get_root().html.add_child(
            folium.Element(summary_html)
        )

        route_map.get_root().html.add_child(
            folium.Element(legend_html)
        )

        # Interactive map controls.
        Fullscreen().add_to(route_map)

        MousePosition(
            position="bottomright"
        ).add_to(route_map)

        # Include route and all markers in map bounds.
        bounds = route_points + [
            start_point,
            finish_point
        ]

        bounds.extend([
            [
                station["latitude"],
                station["longitude"]
            ]
            for station in plan["fuel_stops"]
        ])

        route_map.fit_bounds(
            bounds,
            padding_top_left=(35, 35),
            padding_bottom_right=(35, 35)
        )

        filename = f"route_{uuid.uuid4().hex}.html"

        file_path = self.map_directory / filename

        route_map.save(str(file_path))

        return f"/media/maps/{filename}"
