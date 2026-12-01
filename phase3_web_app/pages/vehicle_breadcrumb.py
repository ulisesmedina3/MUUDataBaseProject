import html
import os
from datetime import datetime
from typing import Any

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium


st.set_page_config(page_title="Vehicle Breadcrumb", layout="wide")

API_BASE_URL = os.getenv(
    "MUU_API_BASE_URL",
    "https://muudatabaseproject.onrender.com/api/v1",
).rstrip("/")
REQUEST_TIMEOUT = 30
PAGE_SIZE = 1000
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


def _fetch_vehicle_breadcrumb(
    vehicle_id: int,
    start_ts: datetime,
    end_ts: datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    time_params = {
        "from_ts": start_ts.isoformat(),
        "to_ts": end_ts.isoformat(),
    }
    pings = _fetch_paginated_items(
        f"{API_BASE_URL}/vehicles/{vehicle_id}/pings",
        time_params,
    )
    # The trips endpoint filters by trip start time, not by interval overlap.
    trips = _fetch_paginated_items(
        f"{API_BASE_URL}/vehicles/{vehicle_id}/trips",
        time_params,
    )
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
        # GeoJSON uses [lon, lat]; Folium expects [lat, lon].
        coordinates.append([latitude, longitude])
        trail.append(
            {
                "ping_id": ping.get("ping_id"),
                "timestamp": ping.get("ts"),
                "latitude": latitude,
                "longitude": longitude,
            }
        )

    trip_ids = [trip["trip_id"] for trip in trips if "trip_id" in trip]
    if trip_ids:
        st.write(
            "Associated trip ID(s) (trip start within the selected time range): "
            + ", ".join(str(trip_id) for trip_id in trip_ids)
        )
    else:
        st.info("No trips start within the selected time range.")

    st.subheader(f"Vehicle {vehicle_id} Breadcrumb ({len(trail)} pings)")
    breadcrumb_map = folium.Map(
        location=coordinates[0],
        zoom_start=14,
        control_scale=True,
    )
    if len(coordinates) > 1:
        folium.PolyLine(
            coordinates,
            color="#168bd2",
            weight=5,
            opacity=0.85,
            tooltip="Vehicle breadcrumb",
        ).add_to(breadcrumb_map)
        breadcrumb_map.fit_bounds(coordinates, padding=(24, 24))

    endpoint_indices = [0] if len(trail) == 1 else [0, len(trail) - 1]
    for index in endpoint_indices:
        ping = trail[index]
        is_start = index == 0
        endpoint_label = (
            "Start / End"
            if len(trail) == 1
            else "Start" if is_start else "End"
        )
        folium.CircleMarker(
            location=coordinates[index],
            radius=7,
            color="white",
            weight=2,
            fill=True,
            fill_color="green" if is_start else "red",
            fill_opacity=1,
            tooltip=endpoint_label,
            popup=folium.Popup(
                (
                    f"<b>{endpoint_label}</b><br>"
                    f"<b>Ping ID:</b> {html.escape(str(ping['ping_id']))}<br>"
                    f"<b>Timestamp:</b> {html.escape(str(ping['timestamp']))}"
                ),
                max_width=320,
            ),
        ).add_to(breadcrumb_map)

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
    "Enter a vehicle and a UTC time range to draw its location-ping trail. "
    "Trip IDs are retrieved for trips starting within that range."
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
