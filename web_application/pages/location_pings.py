
import html
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import folium
import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit_folium import st_folium


load_dotenv()

st.set_page_config(page_title="Latest Location Pings", layout="wide")

API_BASE_URL = os.getenv(
    "MUU_API_BASE_URL",
    "https://muudatabaseproject.onrender.com/api/v1",
).rstrip("/")

if not API_BASE_URL.endswith("/api/v1"):
    API_BASE_URL = f"{API_BASE_URL}/api/v1"

REQUEST_TIMEOUT = 30
VEHICLE_PAGE_SIZE = 1000
DEFAULT_BBOX = "-67.25,18.10,-67.00,18.35"

# Initial zoom level without restricting map navigation.
DEFAULT_ZOOM = 12

VEHICLE_MARKER_HTML = """
<div style="width:34px;height:34px;border-radius:50%;background:#168bd2;
            border:2px solid white;box-shadow:0 1px 5px #555;
            display:flex;align-items:center;justify-content:center;">
  <svg viewBox="0 0 24 24" width="22" height="22" aria-label="Vehicle">
    <path fill="white" d="M5.2 11.1 6.7 6.9a2 2 0 0 1 1.9-1.4h6.8a2 2 0 0 1 1.9 1.4l1.5 4.2 1.2 1.3v5.1h-2v-1.6H6v1.6H4v-5.1l1.2-1.3Zm2.9-3.6L7 10.8h10l-1.1-3.3a.5.5 0 0 0-.5-.3H8.6a.5.5 0 0 0-.5.3ZM7 12.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2Zm10 0a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/>
  </svg>
</div>
"""


def _get_json(
    url: str, params: dict[str, int] | None = None
) -> dict[str, Any]:
    response = requests.get(
        url,
        params=params,
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, dict):
        raise ValueError(f"Unexpected response from {url}")

    return payload


def _fetch_current_location(
    vehicle: dict[str, Any],
    bbox: str,
) -> dict[str, Any] | None:

    vehicle_id = vehicle["vehicle_id"]

    response = requests.get(
        f"{API_BASE_URL}/vehicles/{vehicle_id}/current-location",
        params={"bbox": bbox},
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code == 204:
        return None

    response.raise_for_status()

    location = response.json()

    if not isinstance(location, dict) or "ping_id" not in location:
        raise ValueError(
            f"Unexpected current-location response for vehicle {vehicle_id}"
        )

    return location


@st.cache_data(ttl=60)
def fetch_latest_vehicle_pings(bbox: str) -> list[dict[str, Any]]:

    vehicles: list[dict[str, Any]] = []
    offset = 0
    total = None

    while total is None or offset < total:

        payload = _get_json(
            f"{API_BASE_URL}/vehicles",
            {
                "limit": VEHICLE_PAGE_SIZE,
                "offset": offset,
            },
        )

        page = payload.get("items")
        total = payload.get("count")

        if not isinstance(page, list) or not isinstance(total, int):
            raise ValueError(
                "The vehicles API returned an invalid paginated response"
            )

        vehicles.extend(page)

        if not page:
            break

        offset += len(page)

    # Cap concurrent requests rather than sending one
    # request per vehicle simultaneously.
    with ThreadPoolExecutor(max_workers=8) as executor:
        locations = list(
            executor.map(
                _fetch_current_location,
                vehicles,
                [bbox] * len(vehicles),
            )
        )

    return [
        location
        for location in locations
        if location is not None
    ]


st.title("Latest Vehicle Location Pings")

st.caption(
    "Each marker represents only that vehicle's "
    "most recent recorded ping."
)


if st.button("Refresh latest pings"):
    fetch_latest_vehicle_pings.clear()
    st.rerun()


st.subheader("Filter by bounding box")

if "location_pings_bbox" not in st.session_state:
    st.session_state.location_pings_bbox = DEFAULT_BBOX

west, south, east, north = map(
    float, st.session_state.location_pings_bbox.split(",")
)

with st.form("location_pings_bbox_form"):
    min_lon_col, min_lat_col, max_lon_col, max_lat_col = st.columns(4)

    min_lon = min_lon_col.number_input(
        "Minimum longitude",
        min_value=-180.0,
        max_value=180.0,
        value=west,
        format="%.6f",
    )

    min_lat = min_lat_col.number_input(
        "Minimum latitude",
        min_value=-90.0,
        max_value=90.0,
        value=south,
        format="%.6f",
    )

    max_lon = max_lon_col.number_input(
        "Maximum longitude",
        min_value=-180.0,
        max_value=180.0,
        value=east,
        format="%.6f",
    )

    max_lat = max_lat_col.number_input(
        "Maximum latitude",
        min_value=-90.0,
        max_value=90.0,
        value=north,
        format="%.6f",
    )

    submitted = st.form_submit_button("Search Bounding Box", type="primary")

if submitted:
    if min_lon >= max_lon or min_lat >= max_lat:
        st.error(
            "Minimum longitude and latitude must be "
            "less than their maximum values."
        )
    else:
        st.session_state.location_pings_bbox = (
            f"{min_lon},{min_lat},{max_lon},{max_lat}"
        )
        st.rerun()

bbox = st.session_state.location_pings_bbox
west, south, east, north = map(float, bbox.split(","))


# Retrieve the latest recorded ping for each vehicle.
try:
    latest_pings = fetch_latest_vehicle_pings(bbox)

except (requests.RequestException, ValueError) as exc:
    st.error(f"Could not load latest vehicle pings: {exc}")
    st.stop()


# The API has already filtered each vehicle's latest ping by the bbox.
visible_pings = []

for ping in latest_pings:

    coordinates = ping.get("last_geom", {}).get("coordinates")

    if (
        isinstance(coordinates, list)
        and len(coordinates) >= 2
    ):

        # GeoJSON uses [lon, lat].
        # Leaflet locations use [lat, lon].
        visible_pings.append(
            {
                "vehicle_id": ping["vehicle_id"],
                "plate_number": ping["plate_number"],
                "ping_id": ping["ping_id"],
                "timestamp": ping["last_ts"],
                "speed_kph": ping["speed_kph"],
                "longitude": coordinates[0],
                "latitude": coordinates[1],
            }
        )


# Calculate the initial map center from the selected bbox.
map_center = [
    (min_lat + max_lat) / 2,
    (min_lon + max_lon) / 2,
]


# Create the map without custom geographic or zoom restrictions.
vehicle_map = folium.Map(
    location=map_center,
    zoom_start=DEFAULT_ZOOM,
    control_scale=True,
)

folium.Rectangle(
    bounds=[[south, west], [north, east]],
    color="red",
    weight=2,
    fill=False,
    dash_array="5, 5",
    interactive=False,
    bubbling_mouse_events=False,
).add_to(vehicle_map)
vehicle_map.fit_bounds([[south, west], [north, east]], padding=(20, 20))


# Display each vehicle's latest ping as a marker.
for ping in visible_pings:

    popup = folium.Popup(
        (
            f"<b>Vehicle:</b> {html.escape(str(ping['vehicle_id']))} "
            f"({html.escape(str(ping['plate_number']))})<br>"
            f"<b>Ping ID:</b> {html.escape(str(ping['ping_id']))}<br>"
            f"<b>Timestamp:</b> {html.escape(str(ping['timestamp']))}<br>"
            f"<b>Speed:</b> {html.escape(str(ping['speed_kph']))} km/h"
        ),
        max_width=320,
    )

    folium.Marker(
        location=[
            ping["latitude"],
            ping["longitude"],
        ],
        tooltip=(
            f"Vehicle {ping['vehicle_id']} - "
            f"{ping['plate_number']}"
        ),
        popup=popup,
        icon=folium.DivIcon(
            html=VEHICLE_MARKER_HTML,
            icon_size=(38, 38),
            icon_anchor=(19, 19),
            class_name="vehicle-marker",
        ),
    ).add_to(vehicle_map)


# Display the interactive map.
st_folium(
    vehicle_map,
    width="stretch",
    height=600,
)


# Display the same vehicle records shown on the map.
st.subheader(
    f"Latest pings inside the selected area ({len(visible_pings)})"
)

st.dataframe(
    visible_pings,
    width="stretch",
    hide_index=True,
)
