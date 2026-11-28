import folium
import pandas as pd
import requests
import streamlit as st

from streamlit_folium import st_folium


# REST API endpoint for retrieving road segment geometries.
API_URL = (
    "https://muudatabaseproject.onrender.com"
    "/api/v1/road-segments/geojson"
)

# Maximum number of road segments requested from the API.
PAGE_SIZE = 15000


st.title("Road Segments")

st.write(
    "Visualize road segments and filter them "
    "using geographic coordinates."
)


# ---------------------------------------------------------
# 1. BOUNDING BOX FILTER
# ---------------------------------------------------------

# Preserve the selected bounding box between Streamlit reruns.
if "road_bbox" not in st.session_state:
    st.session_state.road_bbox = None

st.subheader("Bounding Box Filter")

# Group the coordinate inputs inside a form.
with st.form("road_bbox_form"):
    col1, col2 = st.columns(2)

    with col1:
        min_lon = st.number_input(
            "Minimum Longitude",
            value=-67.16,
            min_value=-180.0,
            max_value=180.0,
            format="%.6f",
        )

        min_lat = st.number_input(
            "Minimum Latitude",
            value=18.19,
            min_value=-90.0,
            max_value=90.0,
            format="%.6f",
        )

    with col2:
        max_lon = st.number_input(
            "Maximum Longitude",
            value=-67.13,
            min_value=-180.0,
            max_value=180.0,
            format="%.6f",
        )

        max_lat = st.number_input(
            "Maximum Latitude",
            value=18.22,
            min_value=-90.0,
            max_value=90.0,
            format="%.6f",
        )

    apply_filter = st.form_submit_button("Apply Filter")


# Validate the coordinates before sending them to the API.
if apply_filter:
    if min_lon >= max_lon or min_lat >= max_lat:
        st.error("Invalid bounding box coordinates.")
        st.stop()

    # Convert the coordinates into the API's expected format.
    st.session_state.road_bbox = (
        f"{min_lon},{min_lat},{max_lon},{max_lat}"
    )


# Remove the active bounding box filter.
if st.button("Clear Filter"):
    st.session_state.road_bbox = None


# ---------------------------------------------------------
# 2. RETRIEVE ROAD SEGMENTS FROM THE REST API
# ---------------------------------------------------------

# Define the query parameters.
params = {
    "limit": PAGE_SIZE,
    "offset": 0,
}

# Include the bbox parameter only when a filter is active.
if st.session_state.road_bbox is not None:
    params["bbox"] = st.session_state.road_bbox


try:
    # Send an HTTP GET request to the existing REST API.
    response = requests.get(
        API_URL,
        params=params,
        timeout=60,
    )

    # Raise an exception if the API returns an HTTP error.
    response.raise_for_status()

    # Convert the JSON response into a Python dictionary.
    data = response.json()

except requests.RequestException as exc:
    st.error(f"Unable to retrieve road segments: {exc}")
    st.stop()


# Extract the road segment features from the API response.
features = data["features"]

# Display the number of road segments currently retrieved.
st.metric("Road Segments Displayed", len(features))

# The API count represents all matching database records.
if data["count"] > len(features):
    st.warning(
        f"Displaying {len(features)} of "
        f"{data['count']} matching road segments. "
        "Use a smaller bounding box to narrow the results."
    )


# ---------------------------------------------------------
# 3. CREATE THE INTERACTIVE MAP
# ---------------------------------------------------------

st.subheader("Road Segment Map")

# Create a map initially centered on Mayaguez.
m = folium.Map(
    location=[18.209356, -67.141008],
    zoom_start=14,
    tiles="OpenStreetMap",
)


if features:
    # Draw all road geometries returned by the REST API.
    road_layer = folium.GeoJson(
        data,
        name="Road Segments",

        # Define the appearance of each road.
        style_function=lambda feature: {
            "color": "blue",
            "weight": 4,
            "opacity": 0.8,
        },

        # Highlight a road when the mouse moves over it.
        highlight_function=lambda feature: {
            "color": "orange",
            "weight": 6,
        },

        # Display road information when the road is clicked.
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

    # Adjust the map to fit the retrieved road segments.
    m.fit_bounds(road_layer.get_bounds())


# Draw the selected bounding box on the map.
if st.session_state.road_bbox is not None:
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
        tooltip="Selected Bounding Box",
    ).add_to(m)

    # Center the map on the selected geographic area.
    m.fit_bounds([
        [south, west],
        [north, east],
    ])


# Render the Folium map inside the Streamlit application.
st_folium(
    m,
    height=550,
    use_container_width=True,
    returned_objects=[],
)


# ---------------------------------------------------------
# 4. DISPLAY THE ROAD SEGMENTS TABLE
# ---------------------------------------------------------

st.subheader("Road Segment Records")

# Use the exact same features that were displayed on the map.
records = [
    feature["properties"]
    for feature in features
]

if records:
    # Convert the list of dictionaries into a table.
    dataframe = pd.DataFrame(records)

    # Display the road segment information.
    st.dataframe(
        dataframe,
        use_container_width=True,
        hide_index=True,
    )

else:
    st.info("No road segments found in the selected area.")
