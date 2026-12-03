
import html
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import folium
import requests
import streamlit as st
from branca.element import MacroElement
from dotenv import load_dotenv
from folium.plugins import Draw
from jinja2 import Template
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


class SingleRectangle(MacroElement):
    """Allow only one temporary rectangle on the map."""

    _template = Template("""
        {% macro script(this, kwargs) %}
            var locationMap = {{ this._parent.get_name() }};
            locationMap.on('draw:drawstart', function(e) {
                if (e.layerType === 'rectangle') {
                    var removedLayers = L.layerGroup(
                        drawnItems.getLayers()
                    );
                    drawnItems.clearLayers();
                    locationMap.fire('draw:deleted', {
                        layers: removedLayers
                    });
                }
            });
        {% endmacro %}
    """)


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
    "This dataset displays the most recently recorded geographical "
    "location of each vehicle. Each record contains information "
    "such as the vehicle identifier, license plate number, "
    "timestamp, and recorded speed. You can visualize vehicle"
    "locations and filter them within a selected geographical region. "
)

st.write("")
st.write("")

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
if "location_pings_map_version" not in st.session_state:
    st.session_state.location_pings_map_version = 0


def apply_bbox(west: float, south: float, east: float, north: float) -> None:
    if not (
        -180 <= west < east <= 180
        and -90 <= south < north <= 90
    ):
        st.error(
            "Invalid bounding box. Minimum coordinates "
            "must be smaller than maximum coordinates "
            "and within valid geographic ranges."
        )
        return

    st.session_state.location_pings_bbox = (
        f"{west},{south},{east},{north}"
    )
    st.session_state.location_pings_map_version += 1
    st.rerun()


filter_method = st.radio(
    "Bounding Box Filter Method",
    options=[
        "Draw Bounding Box",
        "Enter Coordinates",
    ],
    horizontal=True,
)

bbox = st.session_state.location_pings_bbox
west, south, east, north = map(float, bbox.split(","))

if filter_method == "Enter Coordinates":
    with st.form(
        key=(
            "location_pings_coordinate_form_"
            f"{st.session_state.location_pings_map_version}"
        )
    ):
        st.subheader("Bounding Box Coordinates")
        col1, col2 = st.columns(2)

        with col1:
            input_west = st.number_input(
                "Minimum Longitude (West)",
                min_value=-180.0,
                max_value=180.0,
                value=west,
                format="%.8f",
                step=0.001,
            )
            input_south = st.number_input(
                "Minimum Latitude (South)",
                min_value=-90.0,
                max_value=90.0,
                value=south,
                format="%.8f",
                step=0.001,
            )

        with col2:
            input_east = st.number_input(
                "Maximum Longitude (East)",
                min_value=-180.0,
                max_value=180.0,
                value=east,
                format="%.8f",
                step=0.001,
            )
            input_north = st.number_input(
                "Maximum Latitude (North)",
                min_value=-90.0,
                max_value=90.0,
                value=north,
                format="%.8f",
                step=0.001,
            )

        submitted = st.form_submit_button(
            "Apply Coordinate Filter",
            type="primary",
        )

    if submitted:
        apply_bbox(input_west, input_south, input_east, input_north)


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
                "ts": ping["last_ts"].replace("T", " ").rstrip("Z"),
                "speed_kph": ping["speed_kph"],
                "longitude": coordinates[0],
                "latitude": coordinates[1],
            }
        )


# Calculate the initial map center from the selected bbox.
map_center = [
    (south + north) / 2,
    (west + east) / 2,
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

if filter_method == "Draw Bounding Box":
    st.info(
        "Select the rectangle tool on the map, draw your desired area, "
        "and press Search Drawn Area. To change your selection, "
        "press the rectangle tool again."
    )

    Draw(
        export=False,
        position="topleft",
        draw_options={
            "polyline": False,
            "polygon": False,
            "circle": False,
            "marker": False,
            "circlemarker": False,
            "rectangle": {
                "shapeOptions": {
                    "color": "green",
                    "weight": 3,
                    "fill": False,
                },
            },
        },
        edit_options={
            "edit": False,
            "remove": False,
        },
    ).add_to(vehicle_map)
    SingleRectangle().add_to(vehicle_map)


# Display each vehicle's latest ping as a marker.
for ping in visible_pings:

    vehicle_id = html.escape(str(ping["vehicle_id"]))
    plate_number = html.escape(str(ping["plate_number"]))
    ping_id = html.escape(str(ping["ping_id"]))
    timestamp = html.escape(str(ping["ts"]))
    speed_kph = html.escape(str(ping["speed_kph"]))

    tooltip = folium.Tooltip(
        (
            f"<b>Vehicle ID:</b> {vehicle_id}<br>"
            f"<b>Plate Number:</b> {plate_number}<br>"
            f"<b>Ping ID:</b> {ping_id}<br>"
            f"<b>Time Stamp:</b> {timestamp}<br>"
            f"<b>Speed kph:</b> {speed_kph} km/h"
        ),
        sticky=False,
    )

    popup = folium.Popup(
        (
            f"<b>Vehicle ID:</b> {vehicle_id}<br>"
            f"<b>Plate Number:</b> {plate_number}<br>"
            f"<b>Ping ID:</b> {ping_id}<br>"
            f"<b>Time Stamp:</b> {timestamp}<br>"
            f"<b>Speed kph:</b> {speed_kph} km/h"
        ),
        max_width=320,
    )

    folium.Marker(
        location=[
            ping["latitude"],
            ping["longitude"],
        ],
        tooltip=tooltip,
        popup=popup,
        icon=folium.DivIcon(
            html=VEHICLE_MARKER_HTML,
            icon_size=(38, 38),
            icon_anchor=(19, 19),
            class_name="vehicle-marker",
        ),
    ).add_to(vehicle_map)


# Display the interactive map.
map_data = st_folium(
    vehicle_map,
    width="stretch",
    height=600,
    key=(
        f"location_pings_map_{filter_method}_"
        f"{st.session_state.location_pings_map_version}"
    ),
    returned_objects=(
        ["all_drawings"]
        if filter_method == "Draw Bounding Box"
        else []
    ),
)

if filter_method == "Draw Bounding Box":
    drawings = map_data.get("all_drawings") or []
    if st.button(
        "Search Drawn Area",
        type="primary",
        disabled=not bool(drawings),
    ):
        geometry = drawings[-1].get("geometry", {})
        if geometry.get("type") == "Polygon":
            coordinates = geometry["coordinates"][0]
            longitudes = [point[0] for point in coordinates]
            latitudes = [point[1] for point in coordinates]
            apply_bbox(
                min(longitudes),
                min(latitudes),
                max(longitudes),
                max(latitudes),
            )
        else:
            st.error("Please draw a valid rectangle.")

with st.expander("Active Bounding Box Coordinates"):
    st.write("West:", west)
    st.write("South:", south)
    st.write("East:", east)
    st.write("North:", north)
    st.code(st.session_state.location_pings_bbox)

# Display the same vehicle records shown on the map.
st.subheader(
    f"Latest pings inside the selected area ({len(visible_pings)})"
)

st.dataframe(
    visible_pings,
    width="stretch",
    hide_index=True,
    column_config={
        "ts": st.column_config.TextColumn("Time Stamp"),
        "speed_kph": st.column_config.NumberColumn("Speed kph"),
    },
)
