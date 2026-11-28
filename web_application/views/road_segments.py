import folium
import pandas as pd
import requests
import streamlit as st

from streamlit_folium import st_folium
from api_client import get_road_segments


def show_road_segments():
    """Display road segments, bbox filters, and a table."""

    st.title("Road Segments")

    # Store the active bounding box between Streamlit reruns.
    if "road_bbox" not in st.session_state:
        st.session_state.road_bbox = None

    # Create the bounding box coordinate-entry form.
    with st.form("road_bbox_form"):
        st.subheader("Bounding Box Filter")

        col1, col2 = st.columns(2)

        with col1:
            min_lon = st.number_input(
                "Minimum longitude",
                value=-67.16,
                min_value=-180.0,
                max_value=180.0,
                format="%.6f",
            )

            min_lat = st.number_input(
                "Minimum latitude",
                value=18.19,
                min_value=-90.0,
                max_value=90.0,
                format="%.6f",
            )

        with col2:
            max_lon = st.number_input(
                "Maximum longitude",
                value=-67.13,
                min_value=-180.0,
                max_value=180.0,
                format="%.6f",
            )

            max_lat = st.number_input(
                "Maximum latitude",
                value=18.22,
                min_value=-90.0,
                max_value=90.0,
                format="%.6f",
            )

        apply_filter = st.form_submit_button("Apply Filter")

    # Validate and store the submitted bounding box.
    if apply_filter:
        if min_lon >= max_lon or min_lat >= max_lat:
            st.error("Invalid bounding box coordinates.")
            return

        st.session_state.road_bbox = (
            f"{min_lon},{min_lat},{max_lon},{max_lat}"
        )

    # Remove the bounding box filter when requested.
    if st.button("Clear Filter"):
        st.session_state.road_bbox = None

    # Retrieve road segments exclusively through the API.
    try:
        geojson = get_road_segments(
            st.session_state.road_bbox
        )
    except requests.RequestException as error:
        st.error(f"Unable to retrieve road segments: {error}")
        return

    # Extract the features returned by the API.
    features = geojson["features"]

    st.metric("Road Segments Found", len(features))

    # Create an interactive map centered on Mayaguez.
    road_map = folium.Map(
        location=[18.201, -67.145],
        zoom_start=14,
        tiles="OpenStreetMap",
    )

    if features:
        # Add the road geometries to the map.
        road_layer = folium.GeoJson(
            geojson,
            name="Road Segments",
            style_function=lambda feature: {
                "color": "#3388ff",
                "weight": 4,
                "opacity": 0.8,
            },

            # Display road information when clicked.
            popup=folium.GeoJsonPopup(
                fields=["name", "speed_limit_kph"],
                aliases=["Street Name", "Speed Limit (km/h)"],
            ),

            # Highlight roads when hovering over them.
            highlight_function=lambda feature: {
                "color": "#ff7800",
                "weight": 6,
            },
        ).add_to(road_map)

        # Adjust the map to fit the returned road segments.
        road_map.fit_bounds(road_layer.get_bounds())

    # Draw the active bounding box on the map.
    if st.session_state.road_bbox:
        west, south, east, north = map(
            float,
            st.session_state.road_bbox.split(","),
        )

        folium.Rectangle(
            bounds=[[south, west], [north, east]],
            color="red",
            weight=2,
            fill=False,
            tooltip="Selected Bounding Box",
        ).add_to(road_map)

        road_map.fit_bounds(
            [[south, west], [north, east]]
        )

    # Display the interactive map inside Streamlit.
    st_folium(
        road_map,
        height=550,
        use_container_width=True,
        returned_objects=[],
    )

    # Build the table using the SAME features as the map.
    st.subheader("Road Segment Records")

    if not features:
        st.info("No road segments found.")
        return

    records = [
        feature["properties"]
        for feature in features
    ]

    dataframe = pd.DataFrame(records)

    st.dataframe(
        dataframe,
        use_container_width=True,
        hide_index=True,
    )