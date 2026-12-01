import folium
import pandas as pd
import requests
import streamlit as st

from streamlit_folium import st_folium


# REST API endpoint.
API_URL = (
    "https://muudatabaseproject.onrender.com"
    "/api/v1/road-segments/geojson"
)

PAGE_SIZE = 15000

st.title("Road Segments")

st.write(
    "Zoom or move the map to your desired location "
    "and press Search This Area."
)


# ---------------------------------------------------------
# 1. INITIALIZE SESSION STATE
# ---------------------------------------------------------

# Initial bounding box around Mayaguez.
if "road_bbox" not in st.session_state:
    st.session_state.road_bbox = (
        "-67.16,18.19,-67.13,18.22"
    )

# Initial map center.
if "road_center" not in st.session_state:
    st.session_state.road_center = [
        18.209356,
        -67.141008,
    ]

# Initial zoom level.
if "road_zoom" not in st.session_state:
    st.session_state.road_zoom = 14


# ---------------------------------------------------------
# 2. RETRIEVE ROAD SEGMENTS FROM THE REST API
# ---------------------------------------------------------

# Cache results to avoid repeated API requests when
# the user moves or zooms the map.
@st.cache_data(ttl=60, show_spinner=False)
def get_road_segments(bbox):
    """Retrieve road segments inside a bounding box."""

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


try:
    with st.spinner("Loading road segments..."):
        data = get_road_segments(
            st.session_state.road_bbox
        )

except requests.RequestException as exc:
    st.error(f"Unable to retrieve road segments: {exc}")
    st.stop()


# Extract the road features from the GeoJSON response.
features = data["features"]

st.metric("Road Segments Displayed", len(features))


# ---------------------------------------------------------
# 3. CREATE THE INTERACTIVE MAP
# ---------------------------------------------------------

st.subheader("Road Segment Map")

# Use the saved center and zoom level.
m = folium.Map(
    location=st.session_state.road_center,
    zoom_start=st.session_state.road_zoom,
    tiles="OpenStreetMap",
    prefer_canvas=True,
)


# Draw the road segments returned by the API.
if features:
    folium.GeoJson(
        data,
        name="Road Segments",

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
    ).add_to(m)


# Convert the last searched bbox into numeric coordinates.
west, south, east, north = map(
    float,
    st.session_state.road_bbox.split(","),
)

# Draw the previously searched geographic area.
folium.Rectangle(
    bounds=[
        [south, west],
        [north, east],
    ],
    color="red",
    weight=2,
    fill=False,
    dash_array="5, 5",
    tooltip="Last Searched Area",
).add_to(m)


# Display the map and retrieve its current boundaries.
map_data = st_folium(
    m,
    height=550,
    use_container_width=True,
    returned_objects=[
        "bounds",
        "zoom",
        "center",
    ],
    key="road_map",
)


# ---------------------------------------------------------
# 4. DYNAMIC BOUNDING BOX
# ---------------------------------------------------------

# Retrieve the currently visible map boundaries.
bounds = map_data.get("bounds")

# Retrieve the current center and zoom.
center = map_data.get("center")
zoom = map_data.get("zoom")

# Preserve the current map position.
if center:
    st.session_state.road_center = [
        center["lat"],
        center["lng"],
    ]

if zoom is not None:
    st.session_state.road_zoom = zoom


# Search the area currently visible on the map.
if st.button(
    "Search This Area",
    type="primary",
    disabled=not bool(bounds),
):
    southwest = bounds["_southWest"]
    northeast = bounds["_northEast"]

    # Automatically obtain the bounding box coordinates.
    min_lon = southwest["lng"]
    min_lat = southwest["lat"]

    max_lon = northeast["lng"]
    max_lat = northeast["lat"]

    # Validate the calculated bounding box.
    if not (
        -180 <= min_lon < max_lon <= 180
        and -90 <= min_lat < max_lat <= 90
    ):
        st.error("Invalid map boundaries.")
    else:
        # Save the new bounding box.
        st.session_state.road_bbox = (
            f"{min_lon},{min_lat},"
            f"{max_lon},{max_lat}"
        )

        # Rerun the page using the new bounding box.
        st.rerun()


# Display the active bounding box for reference.
with st.expander("Bounding Box Coordinates"):
    st.write("West:", west)
    st.write("South:", south)
    st.write("East:", east)
    st.write("North:", north)

    st.code(st.session_state.road_bbox)


# ---------------------------------------------------------
# 5. DISPLAY ROAD SEGMENT RECORDS
# ---------------------------------------------------------

st.subheader("Road Segment Records")

# Extract properties from the same features used by the map.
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
    st.info("No road segments found in the selected area.")

# Warn the user if the request reaches the record limit.
if len(features) >= PAGE_SIZE:
    st.warning(
        "The maximum record limit has been reached. "
        "Zoom in and search a smaller area."
    )
