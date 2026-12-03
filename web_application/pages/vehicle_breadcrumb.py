import html
import os
from datetime import datetime, timezone
from typing import Any

import folium
import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit_folium import st_folium


load_dotenv()

st.set_page_config(page_title="Vehicle Breadcrumb", layout="wide")

API_BASE_URL = os.getenv(
    "MUU_API_BASE_URL",
    "https://muudatabaseproject.onrender.com/api/v1",
).rstrip("/")
if not API_BASE_URL.endswith("/api/v1"):
    API_BASE_URL = f"{API_BASE_URL}/api/v1"
REQUEST_TIMEOUT = 30
PAGE_SIZE = 1000
TRIP_COLORS = [
    "#168bd2",
    "#8a2be2",
    "#ff8c00",
    "#008b8b",
    "#c71585",
    "#6b8e23",
]
# Inclusive timestamp limits found in the supplied location-ping dataset (UTC).
DATASET_START_TS = datetime(2025, 10, 25, 18, 56, 16)
DATASET_END_TS = datetime(2026, 2, 17, 4, 0, 9)
# Keep the submitted trail across reruns triggered by the Streamlit map component.
BREADCRUMB_RESULT_KEY = "vehicle_breadcrumb_result"


def _get_json(
    url: str,
    params: dict[str, int | str],
) -> dict[str, Any]:
    response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError(f"Unexpected response from {url}")
    return payload


def _fetch_paginated_items(
    url: str,
    params: dict[str, int | str],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    offset = 0

    # Keep fetching pages until the API's count is satisfied; otherwise long trails
    # are truncated.
    while True:
        payload = _get_json(
            url,
            {**params, "limit": PAGE_SIZE, "offset": offset},
        )
        page = payload.get("items")
        count = payload.get("count")
        if (
            not isinstance(page, list)
            or not isinstance(count, int)
            or count < 0
            or any(not isinstance(item, dict) for item in page)
        ):
            raise ValueError(
                f"The API returned an invalid paginated response from {url}"
            )

        items.extend(page)
        if not page:
            if len(items) != count:
                raise ValueError(
                    f"The API returned an incomplete paginated response from {url}"
                )
            return items
        if len(items) >= count:
            return items
        offset += len(page)


def _parse_api_timestamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise ValueError("The API returned a missing or invalid timestamp")

    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"The API returned an invalid timestamp: {value}") from exc

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _fetch_vehicle_breadcrumb(
    vehicle_id: int,
    start_ts: datetime,
    end_ts: datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ping_params = {
        "from_ts": start_ts.isoformat(),
        "to_ts": end_ts.isoformat(),
    }
    pings = _fetch_paginated_items(
        f"{API_BASE_URL}/vehicles/{vehicle_id}/pings",
        ping_params,
    )
    # Fetch earlier-starting trips too, so trips overlapping the window aren't missed.
    trip_candidates = _fetch_paginated_items(
        f"{API_BASE_URL}/vehicles/{vehicle_id}/trips",
        {"to_ts": end_ts.isoformat()},
    )
    window_start = _as_utc(start_ts)
    window_end = _as_utc(end_ts)
    trips = [
        trip
        for trip in trip_candidates
        if _parse_api_timestamp(trip.get("start_ts")) <= window_end
        and _parse_api_timestamp(trip.get("end_ts")) >= window_start
    ]
    return pings, trips


def _render_vehicle_breadcrumb(
    vehicle_id: int,
    pings: list[dict[str, Any]],
    trips: list[dict[str, Any]],
) -> None:
    if not pings:
        st.info("No location pings were found for this vehicle and time range.")
        return

    trail: list[dict[str, Any]] = []
    coordinates: list[list[float]] = []
    ping_timestamps: list[datetime] = []
    # The API orders pings by timestamp, then ping ID; keep that order for the line.
    for ping in pings:
        geometry = ping.get("geom")
        point = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if (
            not isinstance(geometry, dict)
            or geometry.get("type") != "Point"
            or not isinstance(point, list)
            or len(point) != 2
            or any(type(value) not in (int, float) for value in point)
            or not (-180 <= point[0] <= 180 and -90 <= point[1] <= 90)
        ):
            raise ValueError(
                f"The API returned invalid geometry for ping {ping.get('ping_id')}"
            )

        longitude, latitude = point
        timestamp = ping.get("ts")
        ping_timestamps.append(_parse_api_timestamp(timestamp))
        # GeoJSON uses [lon, lat]; Folium expects [lat, lon].
        coordinates.append([latitude, longitude])
        trail.append(
            {
                "ping_id": ping.get("ping_id"),
                "timestamp": timestamp,
                "latitude": latitude,
                "longitude": longitude,
                "trip_id": None,
            }
        )

    trip_routes: list[dict[str, Any]] = []
    ping_trip_ids: list[list[Any]] = [[] for _ in trail]
    for trip in trips:
        trip_id = trip.get("trip_id")
        if trip_id is None:
            raise ValueError("The trips API returned a trip without a trip_id")

        trip_start = _parse_api_timestamp(trip.get("start_ts"))
        trip_end = _parse_api_timestamp(trip.get("end_ts"))
        if trip_end < trip_start:
            raise ValueError(f"Trip {trip_id} has an invalid time range")

        ping_indices = [
            index
            for index, timestamp in enumerate(ping_timestamps)
            if trip_start <= timestamp <= trip_end
        ]
        if not ping_indices:
            continue

        trip_routes.append({"trip_id": trip_id, "ping_indices": ping_indices})
        for index in ping_indices:
            ping_trip_ids[index].append(trip_id)

    for ping, associated_trip_ids in zip(trail, ping_trip_ids):
        if associated_trip_ids:
            ping["trip_id"] = ", ".join(
                str(trip_id) for trip_id in associated_trip_ids
            )

    if trip_routes:
        st.write(
            "Trips with pings in this range: "
            + ", ".join(str(route["trip_id"]) for route in trip_routes)
        )
    else:
        st.info("No pings in this range matched a trip interval.")

    st.subheader(f"Vehicle {vehicle_id} Breadcrumb ({len(trail)} pings)")
    breadcrumb_map = folium.Map(
        location=[
            sum(point[0] for point in coordinates) / len(coordinates),
            sum(point[1] for point in coordinates) / len(coordinates),
        ],
        zoom_start=14,
        control_scale=True,
    )
    for route_index, route in enumerate(trip_routes):
        trip_id = route["trip_id"]
        ping_indices = route["ping_indices"]
        route_color = TRIP_COLORS[route_index % len(TRIP_COLORS)]
        trip_layer = folium.FeatureGroup(
            name=f"Trip {trip_id} ({len(ping_indices)} pings)"
        )
        route_coordinates = [coordinates[index] for index in ping_indices]
        if len(route_coordinates) > 1:
            folium.PolyLine(
                route_coordinates,
                color=route_color,
                weight=5,
                opacity=0.85,
                tooltip=f"Trip {trip_id}",
            ).add_to(trip_layer)

        endpoint_indices = (
            [ping_indices[0]]
            if len(ping_indices) == 1
            else [ping_indices[0], ping_indices[-1]]
        )
        for endpoint_index in endpoint_indices:
            ping = trail[endpoint_index]
            is_start = endpoint_index == ping_indices[0]
            endpoint_label = (
                "Only ping in range"
                if len(ping_indices) == 1
                else "First ping in range" if is_start else "Last ping in range"
            )
            folium.CircleMarker(
                location=coordinates[endpoint_index],
                radius=7,
                color="white",
                weight=2,
                fill=True,
                fill_color="green" if is_start else "red",
                fill_opacity=1,
                tooltip=f"Trip {trip_id}: {endpoint_label}",
                popup=folium.Popup(
                    (
                        f"<b>Trip ID:</b> {html.escape(str(trip_id))}<br>"
                        f"<b>{endpoint_label}</b><br>"
                        f"<b>Ping ID:</b> {html.escape(str(ping['ping_id']))}<br>"
                        f"<b>Timestamp:</b> {html.escape(str(ping['timestamp']))}"
                    ),
                    max_width=320,
                ),
            ).add_to(trip_layer)
        trip_layer.add_to(breadcrumb_map)

    assigned_indices = {
        index
        for route in trip_routes
        for index in route["ping_indices"]
    }
    unassigned_indices = [
        index for index in range(len(trail)) if index not in assigned_indices
    ]
    if unassigned_indices:
        unassigned_layer = folium.FeatureGroup(
            name=f"Unmatched pings ({len(unassigned_indices)})"
        )
        for index in unassigned_indices:
            folium.CircleMarker(
                location=coordinates[index],
                radius=3,
                color="#777777",
                fill=True,
                fill_color="#777777",
                fill_opacity=0.7,
                tooltip="Ping not matched to a trip",
            ).add_to(unassigned_layer)
        unassigned_layer.add_to(breadcrumb_map)

    if len(coordinates) > 1:
        breadcrumb_map.fit_bounds(coordinates, padding=(24, 24))
    folium.LayerControl(collapsed=False).add_to(breadcrumb_map)

    st_folium(
        breadcrumb_map,
        use_container_width=True,
        height=600,
        key="vehicle_breadcrumb_map",
        returned_objects=[],
    )
    st.dataframe(trail, use_container_width=True, hide_index=True)


st.title("Vehicle Breadcrumb")

st.caption(
    "This dataset contains historical vehicle location "
    "records used to reconstruct vehicle movement over time. "
    "By selecting a vehicle and a specific time interval, you "
    "can visualize its recorded trajectory, examine its movement patterns, "
    "and identify the associated trip."
)

st.write("")
st.write("")

st.caption(
    "Enter a vehicle and a UTC time range to draw its "
    "location-ping trail. Pings are grouped into separate "
    "trip trails; unmatched pings are shown without "
    "connecting lines."
)

st.caption(
    "Available dataset range (UTC): "
    f"{DATASET_START_TS:%Y-%m-%d %H:%M:%S} to "
    f"{DATASET_END_TS:%Y-%m-%d %H:%M:%S}."
)

with st.form("vehicle_breadcrumb_form"):
    vehicle_id = st.number_input(
        "Vehicle ID",
        min_value=1,
        value=1,
        step=1,
    )
    start_col, end_col = st.columns(2)
    start_ts = start_col.datetime_input(
        "Start timestamp (UTC)",
        value=DATASET_START_TS,
        min_value=DATASET_START_TS,
        max_value=DATASET_END_TS,
    )
    end_ts = end_col.datetime_input(
        "End timestamp (UTC)",
        value=DATASET_END_TS,
        min_value=DATASET_START_TS,
        max_value=DATASET_END_TS,
    )
    submitted = st.form_submit_button("Show Breadcrumb", type="primary")

if submitted:
    if start_ts >= end_ts:
        st.session_state.pop(BREADCRUMB_RESULT_KEY, None)
        st.error("The start timestamp must be earlier than the end timestamp.")
    else:
        try:
            with st.spinner("Loading vehicle breadcrumb..."):
                pings, trips = _fetch_vehicle_breadcrumb(
                    int(vehicle_id),
                    start_ts,
                    end_ts,
                )
            st.session_state[BREADCRUMB_RESULT_KEY] = {
                "vehicle_id": int(vehicle_id),
                "pings": pings,
                "trips": trips,
            }
        except (requests.RequestException, ValueError) as exc:
            st.session_state.pop(BREADCRUMB_RESULT_KEY, None)
            st.error(f"Could not load vehicle breadcrumb: {exc}")

breadcrumb_result = st.session_state.get(BREADCRUMB_RESULT_KEY)
if breadcrumb_result is not None:
    try:
        _render_vehicle_breadcrumb(
            breadcrumb_result["vehicle_id"],
            breadcrumb_result["pings"],
            breadcrumb_result["trips"],
        )
    except ValueError as exc:
        st.session_state.pop(BREADCRUMB_RESULT_KEY, None)
        st.error(f"Could not display vehicle breadcrumb: {exc}")
