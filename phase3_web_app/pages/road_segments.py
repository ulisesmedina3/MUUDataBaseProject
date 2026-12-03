
import os

import folium
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

from folium.plugins import Draw
from streamlit_folium import st_folium
from branca.element import MacroElement
from jinja2 import Template

load_dotenv()

API_BASE_URL = os.getenv(
    "MUU_API_BASE_URL",
    "https://muudatabaseproject.onrender.com/api/v1",
).rstrip("/")
if not API_BASE_URL.endswith("/api/v1"):
    API_BASE_URL = f"{API_BASE_URL}/api/v1"
API_URL = f"{API_BASE_URL}/road-segments/geojson"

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
DEFAULT_BBOX = "-67.16,18.19,-67.13,18.22"

class SingleRectangle(MacroElement):
    """Allow only one temporary rectangle on the map."""

    _template = Template("""
        {% macro script(this, kwargs) %}

            // Retrieve the current Leaflet map.
            var roadMap = {{ this._parent.get_name() }};

            // Execute when the user activates the drawing tool.
            roadMap.on('draw:drawstart', function(e) {

                if (e.layerType === 'rectangle') {

                    // Store the previous drawings.
                    var removedLayers = L.layerGroup(
                        drawnItems.getLayers()
                    );

                    // Remove all previously drawn rectangles.
                    drawnItems.clearLayers();

                    // Notify the map that drawings were removed.
                    roadMap.fire('draw:deleted', {
                        layers: removedLayers
                    });
                }
            });

        {% endmacro %}
    """)
st.title("Road Segments")

st.write(
    "Draw a rectangle on the map or manually enter "
    "coordinates to filter road segments."
)


# ---------------------------------------------------------
# 1. INITIALIZE SESSION STATE
# ---------------------------------------------------------

if "road_bbox" not in st.session_state:
    st.session_state.road_bbox = DEFAULT_BBOX

if "road_data" not in st.session_state:
    st.session_state.road_data = None

if "road_map_version" not in st.session_state:
    st.session_state.road_map_version = 0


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


# ---------------------------------------------------------
# 3. VALIDATE AND APPLY BOUNDING BOX
# ---------------------------------------------------------

def apply_bbox(west, south, east, north):
    """Validate coordinates and retrieve filtered roads."""

    # Validate longitude and latitude ranges.
    if not (
        -180 <= west < east <= 180
        and -90 <= south < north <= 90
    ):
        st.error(
            "Invalid bounding box. Minimum coordinates "
            "must be smaller than maximum coordinates."
        )
        return

    # Restrict searches to the project's geographic region.
    if not (
        MIN_LON <= west < east <= MAX_LON
        and MIN_LAT <= south < north <= MAX_LAT
    ):
        st.error(
            "The bounding box must be inside "
            "the permitted geographic region."
        )
        return

    # Format coordinates as required by the REST API.
    new_bbox = f"{west},{south},{east},{north}"

    try:
        with st.spinner("Searching roads..."):
            new_data = get_road_segments(new_bbox)

        # Update the map and table only after a
        # successful API request.
        st.session_state.road_data = new_data
        st.session_state.road_bbox = new_bbox

        # Recreate the map after a successful search.
        # This also removes previously drawn rectangles.
        st.session_state.road_map_version += 1

        st.rerun()

    except requests.RequestException as exc:
        st.error(f"Search failed: {exc}")


# ---------------------------------------------------------
# 4. INITIAL DATA RETRIEVAL
# ---------------------------------------------------------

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


data = st.session_state.road_data
features = data["features"]

# Retrieve the coordinates of the last successful search.
west, south, east, north = map(
    float,
    st.session_state.road_bbox.split(","),
)

st.metric("Road Segments Displayed", len(features))


# ---------------------------------------------------------
# 5. SELECT BOUNDING BOX FILTER METHOD
# ---------------------------------------------------------

filter_method = st.radio(
    "Bounding Box Filter Method",
    options=[
        "Draw Bounding Box",
        "Enter Coordinates",
    ],
    horizontal=True,
)


# ---------------------------------------------------------
# 6. MANUAL COORDINATE ENTRY
# ---------------------------------------------------------

if filter_method == "Enter Coordinates":

    with st.form(
        key=(
            "road_coordinate_form_"
            f"{st.session_state.road_map_version}"
        )
    ):

        st.subheader("Bounding Box Coordinates")

        col1, col2 = st.columns(2)

        with col1:

            input_west = st.number_input(
                "Minimum Longitude (West)",
                min_value=MIN_LON,
                max_value=MAX_LON,
                value=west,
                format="%.8f",
                step=0.001,
            )

            input_south = st.number_input(
                "Minimum Latitude (South)",
                min_value=MIN_LAT,
                max_value=MAX_LAT,
                value=south,
                format="%.8f",
                step=0.001,
            )

        with col2:

            input_east = st.number_input(
                "Maximum Longitude (East)",
                min_value=MIN_LON,
                max_value=MAX_LON,
                value=east,
                format="%.8f",
                step=0.001,
            )

            input_north = st.number_input(
                "Maximum Latitude (North)",
                min_value=MIN_LAT,
                max_value=MAX_LAT,
                value=north,
                format="%.8f",
                step=0.001,
            )

        submitted = st.form_submit_button(
            "Apply Coordinate Filter",
            type="primary",
        )

    if submitted:
        apply_bbox(
            input_west,
            input_south,
            input_east,
            input_north,
        )


# ---------------------------------------------------------
# 7. CREATE THE BASE MAP
# ---------------------------------------------------------

st.subheader("Road Segment Map")

m = folium.Map(
    location=DEFAULT_CENTER,
    zoom_start=DEFAULT_ZOOM,
    tiles="OpenStreetMap",

    # Restrict zoom levels.
    min_zoom=MIN_ZOOM,
    max_zoom=MAX_ZOOM,

    # Enable geographic boundaries.
    max_bounds=True,

    min_lat=MIN_LAT,
    max_lat=MAX_LAT,
    min_lon=MIN_LON,
    max_lon=MAX_LON,

    # Prevent dragging beyond the geographic boundaries.
    max_bounds_viscosity=1.0,
)


# Create a separate layer for the road segments.
road_layer = folium.FeatureGroup(
    name="Road Segments"
).add_to(m)


# ---------------------------------------------------------
# 8. DRAW ROAD SEGMENTS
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
# 9. DISPLAY THE LAST SEARCHED BOUNDING BOX
# ---------------------------------------------------------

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

).add_to(m)


# Automatically position the map around the last
# successfully searched bounding box.
m.fit_bounds(
    [
        [south, west],
        [north, east],
    ],
    padding=(20, 20),
    max_zoom=MAX_ZOOM,
)

# ---------------------------------------------------------
# 10. ENABLE THE RECTANGLE DRAWING TOOL
# ---------------------------------------------------------

if filter_method == "Draw Bounding Box":

    st.info(
        "Select the rectangle tool on the map, "
        "draw your desired area, and press "
        "Search Drawn Area. To change your selection, "
        "press the rectangle tool again."
    )

    Draw(
        export=False,
        position="topleft",

        # Only allow rectangle drawings.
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

        # Disable editing and remove the trash can.
        edit_options={
            "edit": False,
            "remove": False,
        },

    ).add_to(m)

    # Automatically remove previous rectangles
    # when the drawing tool is activated again.
    SingleRectangle().add_to(m)


# ---------------------------------------------------------
# 11. DISPLAY THE INTERACTIVE MAP
# ---------------------------------------------------------

map_data = st_folium(
    m,
    height=550,
    use_container_width=True,

    # Keep the component stable until a new search
    # succeeds or the filter method changes.
    key=(
        f"road_map_{filter_method}_"
        f"{st.session_state.road_map_version}"
    ),

    # Only return drawing information.
    # Zooming and dragging do not need to trigger reruns.
    returned_objects=(
        ["all_drawings"]
        if filter_method == "Draw Bounding Box"
        else []
    ),
)


# ---------------------------------------------------------
# 12. EXTRACT COORDINATES FROM DRAWN RECTANGLE
# ---------------------------------------------------------

if filter_method == "Draw Bounding Box":

    drawings = map_data.get("all_drawings") or []

    if st.button(
        "Search Drawn Area",
        type="primary",
        disabled=not bool(drawings),
    ):

        # Use the most recently drawn rectangle.
        rectangle = drawings[-1]

        geometry = rectangle.get("geometry", {})

        if geometry.get("type") == "Polygon":

            coordinates = geometry["coordinates"][0]

            # GeoJSON stores coordinates in the order:
            # [longitude, latitude].
            longitudes = [
                point[0] for point in coordinates
            ]

            latitudes = [
                point[1] for point in coordinates
            ]

            # Calculate the four bounding box limits.
            drawn_west = min(longitudes)
            drawn_south = min(latitudes)
            drawn_east = max(longitudes)
            drawn_north = max(latitudes)

            apply_bbox(
                drawn_west,
                drawn_south,
                drawn_east,
                drawn_north,
            )

        else:
            st.error(
                "Please draw a valid rectangle."
            )


# ---------------------------------------------------------
# 13. DISPLAY ACTIVE BOUNDING BOX COORDINATES
# ---------------------------------------------------------

with st.expander("Active Bounding Box Coordinates"):

    st.write("West:", west)
    st.write("South:", south)
    st.write("East:", east)
    st.write("North:", north)

    st.code(st.session_state.road_bbox)


# ---------------------------------------------------------
# 14. DISPLAY ROAD SEGMENT TABLE
# ---------------------------------------------------------

st.subheader("Road Segment Records")

# The table uses the same features displayed on the map.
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
        "Select a smaller bounding box."
    )
