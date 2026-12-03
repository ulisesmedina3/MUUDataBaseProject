import folium
import pandas as pd
import requests
import streamlit as st

from streamlit_folium import st_folium


API_URL = (
    "https://muudatabaseproject.onrender.com"
    "/api/v1/road-segments/geojson"
)

PAGE_SIZE = 15000

# Initial map configuration.
DEFAULT_CENTER = [18.209356, -67.141008]
DEFAULT_ZOOM = 14

# Zoom restrictions.
MIN_ZOOM = 12
MAX_ZOOM = 19

# Geographic boundaries.
MIN_LAT = 18.12627578316889
MAX_LAT = 18.30564012225866

MIN_LON = -67.2356414794922
MAX_LON = -66.9939422607422

# Initial search area.
DEFAULT_BBOX = (
    "-67.16,18.19,-67.13,18.22"
)

st.title("Road Segments")

st.write(
    "Zoom or move the map to your desired location "
    "and press Search This Area."
)


# ---------------------------------------------------------
# 1. INITIALIZE SESSION STATE
# ---------------------------------------------------------

if "road_bbox" not in st.session_state:
    st.session_state.road_bbox = DEFAULT_BBOX

if "road_center" not in st.session_state:
    st.session_state.road_center = DEFAULT_CENTER

if "road_zoom" not in st.session_state:
    st.session_state.road_zoom = DEFAULT_ZOOM

if "road_data" not in st.session_state:
    st.session_state.road_data = None


# ---------------------------------------------------------
# 2. RETRIEVE ROAD SEGMENTS
# ---------------------------------------------------------

def get_road_segments(bbox):
    """Retrieve road segments through the REST API."""

    params = {
        "limit": PAGE_SIZE,
        "offset": 0,
        "bbox": bbox,
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=60,
    )

    response.raise_for_status()

    return response.json()


# Only retrieve data automatically on the initial load.
if st.session_state.road_data is None:
    try:
        with st.spinner("Loading road segments..."):
            st.session_state.road_data = (
                get_road_segments(
                    st.session_state.road_bbox
                )
            )

    except requests.RequestException as exc:
        st.error(f"Unable to retrieve roads: {exc}")
        st.stop()


# Use the previously retrieved API response.
data = st.session_state.road_data
features = data["features"]

st.metric("Road Segments Displayed", len(features))


# ---------------------------------------------------------
# 3. CREATE THE BASE MAP
# ---------------------------------------------------------

st.subheader("Road Segment Map")

# Keep the base map configuration constant.
m = folium.Map(
    location=DEFAULT_CENTER,
    zoom_start=DEFAULT_ZOOM,
    tiles="OpenStreetMap",

    # Restrict zoom levels.
    min_zoom=MIN_ZOOM,
    max_zoom=MAX_ZOOM,

    # Enable geographic boundaries.
    max_bounds=True,

    # Define the permitted geographic region.
    min_lat=MIN_LAT,
    max_lat=MAX_LAT,
    min_lon=MIN_LON,
    max_lon=MAX_LON,

    # Prevent dragging beyond the map boundaries.
    max_bounds_viscosity=1.0,
)


# Create a separate layer for roads and the bounding box.
road_layer = folium.FeatureGroup(
    name="Road Segments"
)


# ---------------------------------------------------------
# 4. DRAW ROAD SEGMENTS
# ---------------------------------------------------------

if features:
    folium.GeoJson(
        data,

        style_function=lambda feature: {
            "color": "blue",
            "weight": 4,
            "opacity": 0.8,
        },

        highlight_function=lambda feature: {
            "color": "orange",
            "weight": 6,
        },

        popup=folium.GeoJsonPopup(
            fields=[
                "name",
                "speed_limit_kph",
            ],
            aliases=[
                "Street Name:",
                "Speed Limit (km/h):",
            ],
        ),
    ).add_to(road_layer)


# ---------------------------------------------------------
# 5. DRAW THE LAST SEARCHED BOUNDING BOX
# ---------------------------------------------------------

west, south, east, north = map(
    float,
    st.session_state.road_bbox.split(","),
)

folium.Rectangle(
    bounds=[
        [south, west],
        [north, east],
    ],
    color="red",
    weight=2,
    fill=False,
    dash_array="5, 5",

    # Prevent the rectangle from blocking road clicks.
    interactive=False,
    bubbling_mouse_events=False,

).add_to(road_layer)


# ---------------------------------------------------------
# 6. DISPLAY THE MAP
# ---------------------------------------------------------

map_data = st_folium(
    m,
    height=550,
    use_container_width=True,

    # Keep the same component identifier.
    key="road_map",

    # Dynamically update the map layer.
    feature_group_to_add=road_layer,

    # Preserve the last searched map position.
    center=st.session_state.road_center,
    zoom=st.session_state.road_zoom,

    # Retrieve only the information we need.
    returned_objects=[
        "bounds",
        "center",
        "zoom",
    ],
)


# ---------------------------------------------------------
# 7. SEARCH THE CURRENTLY VISIBLE AREA
# ---------------------------------------------------------

bounds = map_data.get("bounds")

if st.button(
    "Search This Area",
    type="primary",
    disabled=not bool(bounds),
):
    southwest = bounds.get("_southWest")
    northeast = bounds.get("_northEast")

    if southwest and northeast:

        min_lon = southwest["lng"]
        min_lat = southwest["lat"]

        max_lon = northeast["lng"]
        max_lat = northeast["lat"]

        # Validate the selected geographic area.
        if not (
            -180 <= min_lon < max_lon <= 180
            and -90 <= min_lat < max_lat <= 90
        ):
            st.error("Invalid map boundaries.")

        else:
            new_bbox = (
                f"{min_lon},{min_lat},"
                f"{max_lon},{max_lat}"
            )

            try:
                # Only send a new request when the user
                # explicitly searches an area.
                with st.spinner("Searching roads..."):
                    new_data = get_road_segments(
                        new_bbox
                    )

                # Update the session only after a
                # successful API request.
                st.session_state.road_data = new_data
                st.session_state.road_bbox = new_bbox

                # Preserve the selected map position.
                center = map_data.get("center")

                if center:
                    st.session_state.road_center = [
                        center["lat"],
                        center["lng"],
                    ]

                zoom = map_data.get("zoom")

                if zoom is not None:
                    st.session_state.road_zoom = zoom

                st.rerun()

            except requests.RequestException as exc:
                st.error(f"Search failed: {exc}")


# ---------------------------------------------------------
# 8. DISPLAY BOUNDING BOX COORDINATES
# ---------------------------------------------------------

with st.expander("Bounding Box Coordinates"):
    st.write("West:", west)
    st.write("South:", south)
    st.write("East:", east)
    st.write("North:", north)

    st.code(st.session_state.road_bbox)


# ---------------------------------------------------------
# 9. DISPLAY ROAD SEGMENT TABLE
# ---------------------------------------------------------

st.subheader("Road Segment Records")

records = [
    feature["properties"]
    for feature in features
]

if records:
    dataframe = pd.DataFrame(records)

    st.dataframe(
        dataframe,
        use_container_width=True,
        hide_index=True,
    )

else:
    st.info(
        "No road segments found in the selected area."
    )


if len(features) >= PAGE_SIZE:
    st.warning(
        "Maximum record limit reached. "
        "Zoom in and search a smaller area."
    )
