import os

import folium
import pandas as pd
import requests
import streamlit as st
from branca.element import MacroElement, Template
from dotenv import load_dotenv
from folium.plugins import Draw
from streamlit_folium import st_folium


load_dotenv()

API_BASE_URL = os.getenv(
    "MUU_API_BASE_URL",
    "https://muudatabaseproject.onrender.com/api/v1",
).rstrip("/")
if not API_BASE_URL.endswith("/api/v1"):
    API_BASE_URL = f"{API_BASE_URL}/api/v1"

URL = f"{API_BASE_URL}/parking-areas"
PAGE_SIZE = 100
DEFAULT_CENTER = [18.209356, -67.141008]
DEFAULT_ZOOM = 14
DEFAULT_BBOX = "-67.16,18.19,-67.13,18.22"


class SingleRectangle(MacroElement):
    """Remove the previous temporary selection when drawing a new one."""

    _template = Template("""
        {% macro script(this, kwargs) %}
        {{ this._parent.get_name() }}.on('draw:drawstart', function(e) {
            if (e.layerType === 'rectangle') {
                var group = {{ this.drawn_layer.get_name() }};
                var removed = L.layerGroup(group.getLayers());
                group.clearLayers();
                {{ this._parent.get_name() }}.fire('draw:deleted', {
                    layers: removed
                });
            }
        });
        {% endmacro %}
    """)

    def __init__(self, drawn_layer):
        super().__init__()
        self._name = "SingleRectangle"
        self.drawn_layer = drawn_layer


# ---------------------------------------------------------
# 1. RETRIEVE FILTERED PARKING AREAS
# ---------------------------------------------------------


def get_parking_areas(bbox):
    """Retrieve all pages of matching parking areas through the REST API."""
    records = []
    seen_ids = set()
    page_size = PAGE_SIZE
    offset = 0

    while True:
        response = requests.get(
            URL,
            params={"bbox": bbox, "limit": page_size, "offset": offset},
            timeout=30,
        )
        # Keep compatibility if the API only permits a smaller page size.
        if offset == 0 and page_size != 10 and response.status_code in (400, 422):
            page_size = 10
            continue
        response.raise_for_status()
        page = response.json()["items"]
        if not page:
            break

        for area in page:
            area_id = area["parking_area_id"]
            if area_id in seen_ids:
                raise ValueError("Parking API returned duplicate IDs across pages.")
            seen_ids.add(area_id)
            records.append(area)

        # Advance by actual returned rows, even if the API caps page size.
        # An empty page marks the end regardless of the meaning of 'count'.
        offset += len(page)

    # Some API responses may omit geometry from the paginated records.
    # In that case, retrieve geometries and join ONLY the matching IDs.
    def has_geometry(area):
        geom = area.get("geom")
        return (isinstance(geom, dict)
                and geom.get("type") in ("Polygon", "MultiPolygon")
                and bool(geom.get("coordinates")))

    geometry_by_id = {}
    if any(not has_geometry(area) for area in records):
        response = requests.get(f"{URL}/geometries", timeout=30)
        response.raise_for_status()
        geometry_by_id = {
            area["parking_area_id"]: area
            for area in response.json()
        }

    features = []
    for area in records:
        source = area if has_geometry(area) else geometry_by_id.get(
            area["parking_area_id"], {}
        )
        if not has_geometry(source):
            raise ValueError(
                f"Missing geometry for parking area {area['parking_area_id']}."
            )

        # Both the popup and the table use these same API properties.
        properties = {
            key: value for key, value in area.items() if key != "geom"
        }
        for key in ("name", "capacity"):
            if key not in properties:
                properties[key] = source.get(key)

        features.append({
            "type": "Feature",
            "geometry": source["geom"],
            "properties": properties,
        })

    return {"type": "FeatureCollection", "features": features}


# ---------------------------------------------------------
# 2. INITIALIZE SESSION STATE AND APPLY FILTERS
# ---------------------------------------------------------

st.title("Parking Areas")

st.caption(
    "This dataset contains geographical information about "
    "parking areas, including their unique identifiers, "
    "names, boundaries, and parking capacities. You "
    "can visualize parking areas on an interactive map "
    "and filter the results by selecting a specific "
    "geographical region. "
 
)

st.write("")
st.write("")

st.write("Draw a rectangle or enter coordinates to filter parking areas.")

if "parking_bbox" not in st.session_state:
    st.session_state.parking_bbox = DEFAULT_BBOX
if "parking_data" not in st.session_state:
    st.session_state.parking_data = None
if "parking_map_version" not in st.session_state:
    st.session_state.parking_map_version = 0


def apply_bbox(west, south, east, north):
    """Validate the bbox and replace the map/table data after a successful search."""
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        st.error("Minimum coordinates must be smaller than maximum coordinates.")
        return

    bbox = f"{west},{south},{east},{north}"
    try:
        with st.spinner("Searching parking areas..."):
            data = get_parking_areas(bbox)
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        st.error(f"Search failed: {exc}")
        return

    st.session_state.parking_bbox = bbox
    st.session_state.parking_data = data
    st.session_state.parking_map_version += 1
    st.rerun()


if st.session_state.parking_data is None:
    try:
        with st.spinner("Loading parking areas..."):
            st.session_state.parking_data = get_parking_areas(
                st.session_state.parking_bbox
            )
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        st.error(f"Unable to retrieve parking areas: {exc}")
        st.stop()

# One source of truth for both visualizations.
data = st.session_state.parking_data
features = data["features"]
west, south, east, north = map(float, st.session_state.parking_bbox.split(","))

st.metric("Parking Areas Displayed", len(features))

# ---------------------------------------------------------
# 3. MANUAL COORDINATE ENTRY
# ---------------------------------------------------------

filter_method = st.radio(
    "Bounding Box Filter Method",
    ["Draw Bounding Box", "Enter Coordinates"],
    horizontal=True,
)

if filter_method == "Enter Coordinates":
    with st.form(f"parking_coordinate_form_{st.session_state.parking_map_version}"):
        st.subheader("Bounding Box Coordinates")
        col1, col2 = st.columns(2)
        with col1:
            input_west = st.number_input(
                "Minimum Longitude (West)", -180.0, 180.0, west,
                step=0.001, format="%.8f",
            )
            input_south = st.number_input(
                "Minimum Latitude (South)", -90.0, 90.0, south,
                step=0.001, format="%.8f",
            )
        with col2:
            input_east = st.number_input(
                "Maximum Longitude (East)", -180.0, 180.0, east,
                step=0.001, format="%.8f",
            )
            input_north = st.number_input(
                "Maximum Latitude (North)", -90.0, 90.0, north,
                step=0.001, format="%.8f",
            )
        submitted = st.form_submit_button("Apply Coordinate Filter", type="primary")

    if submitted:
        apply_bbox(input_west, input_south, input_east, input_north)

# ---------------------------------------------------------
# 4. CREATE MAP AND DRAW ONLY FILTERED PARKING AREAS
# ---------------------------------------------------------

st.subheader("Parking Area Map")
m = folium.Map(location=DEFAULT_CENTER, zoom_start=DEFAULT_ZOOM,
               tiles="OpenStreetMap")

if features:
    folium.GeoJson(
        data,
        name="Parking Areas",
        style_function=lambda feature: {
            "color": "blue", "weight": 2, "fillOpacity": 0.25,
        },
        highlight_function=lambda feature: {
            "color": "orange", "weight": 4, "fillOpacity": 0.4,
        },
        popup=folium.GeoJsonPopup(
            fields=["name", "parking_area_id", "capacity"],
            aliases=["Name:", "Parking Area ID:", "Capacity:"],
        ),
    ).add_to(m)

# The last successful search rectangle is only a visual reference.
# It cannot intercept clicks intended for the parking polygons.
folium.Rectangle(
    bounds=[[south, west], [north, east]],
    color="red", weight=2, fill=False, dash_array="5, 5",
    interactive=False, bubbling_mouse_events=False,
).add_to(m)
m.fit_bounds([[south, west], [north, east]], padding=(20, 20))

# ---------------------------------------------------------
# 5. ENABLE RECTANGLE DRAWING
# ---------------------------------------------------------

if filter_method == "Draw Bounding Box":
    st.info("Draw a rectangle, then press Search Drawn Area. "
            "Start drawing again to replace the temporary rectangle.")
    drawn_layer = folium.FeatureGroup(name="Temporary Selection").add_to(m)
    Draw(
        feature_group=drawn_layer,
        export=False,
        position="topleft",
        show_geometry_on_click=False,
        draw_options={
            "polyline": False, "polygon": False, "circle": False,
            "marker": False, "circlemarker": False,
            "rectangle": {"shapeOptions": {
                "color": "green", "weight": 3, "fill": False,
            }},
        },
        edit_options={"edit": False, "remove": False},
    ).add_to(m)
    SingleRectangle(drawn_layer).add_to(m)

map_data = st_folium(
    m,
    height=550,
    use_container_width=True,
    key=f"parking_map_{filter_method}_{st.session_state.parking_map_version}",
    # Do not rerun Streamlit just because the user pans or zooms.
    returned_objects=["all_drawings"] if filter_method == "Draw Bounding Box" else [],
)

if filter_method == "Draw Bounding Box":
    drawings = map_data.get("all_drawings") or []
    if st.button("Search Drawn Area", type="primary", disabled=not bool(drawings)):
        geometry = drawings[-1].get("geometry", {})
        if geometry.get("type") == "Polygon":
            ring = geometry["coordinates"][0]
            # GeoJSON uses longitude first, latitude second.
            longitudes = [point[0] for point in ring]
            latitudes = [point[1] for point in ring]
            apply_bbox(min(longitudes), min(latitudes),
                       max(longitudes), max(latitudes))
        else:
            st.error("Please draw a valid rectangle.")

# ---------------------------------------------------------
# 6. DISPLAY EXACTLY THE SAME RECORDS IN THE TABLE
# ---------------------------------------------------------

with st.expander("Active Bounding Box Coordinates"):
    st.write("West:", west)
    st.write("South:", south)
    st.write("East:", east)
    st.write("North:", north)
    st.code(st.session_state.parking_bbox)

st.subheader("Parking Area Records")
records = [feature["properties"] for feature in features]
if records:
    st.dataframe(pd.DataFrame(records), use_container_width=True, hide_index=True)
else:
    st.info("No parking areas found in the selected area.")
