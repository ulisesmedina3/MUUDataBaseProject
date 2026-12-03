import streamlit as st
import folium
from branca.element import MacroElement, Template
from folium.plugins import Draw
import requests

from streamlit_folium import st_folium

URL = "https://muudatabaseproject.onrender.com/api/v1/parking-areas"
TEST_URL = "http://127.0.0.1:5000/api/v1/parking-areas"
PAGE_SIZE = 10
PAGE_NUM = 1

# Functions -----------
def extractParkingAreaInfo(data):
    extracted_info = []
    for area in data:
        extracted_info.append({"parking_area_id": area["parking_area_id"],
                               "name": area["name"],
                               "geometry": [[lat, lon] for lon, lat in area["geom"]["coordinates"][0]],
                               "capacity": area["capacity"]})
    return extracted_info

def filterParkingAreasByBoundingBox(bbox, page_num):
    try:
        response = requests.get(
            URL,
            params={
                "bbox": bbox,
                "limit": PAGE_SIZE,
                "offset": (page_num - 1) * PAGE_SIZE,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        st.error(f"{exc}")
        return {"items": [], "count": 0}
    return data
# ----------------------
# PAGE_NUM = st.pagination(10)

params = {
    "limit": PAGE_SIZE,
    "offset": ((PAGE_NUM - 1) * PAGE_SIZE)
}

try:
    response = requests.get(f"{URL}/geometries")
    response.raise_for_status()
    data = response.json()
except requests.RequestException as exc:
    st.error(f"{exc}")

# st.write(f"{data[0]["geom"]["coordinates"][0][0]}")

st.header("Parking Areas")

data = extractParkingAreaInfo(data)
# st.dataframe(data)

m = folium.Map(location=[18.209356,-67.141008], zoom_start=16)

#Prompts User to choose between manually imputting the bbox or draw it on the map
filter_mode = st.radio(
    "Bounding box input",
    ["Draw on map", "Enter manually"],
    horizontal=True,
)

# 
manual_bbox = None
if filter_mode == "Enter manually":
    st.subheader("Enter bounding box coordinates")
    with st.form("manual_bbox_form"):
        min_lon_col, min_lat_col, max_lon_col, max_lat_col = st.columns(4)
        min_lon = min_lon_col.number_input(
            "Minimum longitude",
            min_value=-180.0,
            max_value=180.0,
            value=-67.25,
            format="%.6f",
        )
        min_lat = min_lat_col.number_input(
            "Minimum latitude",
            min_value=-90.0,
            max_value=90.0,
            value=18.10,
            format="%.6f",
        )
        max_lon = max_lon_col.number_input(
            "Maximum longitude",
            min_value=-180.0,
            max_value=180.0,
            value=-67.00,
            format="%.6f",
        )
        max_lat = max_lat_col.number_input(
            "Maximum latitude",
            min_value=-90.0,
            max_value=90.0,
            value=18.35,
            format="%.6f",
        )
        manual_bbox_submitted = st.form_submit_button("Apply bounding box")

    if manual_bbox_submitted:
        if min_lon >= max_lon or min_lat >= max_lat:
            st.error("Minimum coordinates must be less than maximum coordinates.")
        else:
            st.session_state.manual_parking_area_bbox = (
                f"{min_lon},{min_lat},{max_lon},{max_lat}"
            )
    manual_bbox = st.session_state.get("manual_parking_area_bbox")
    if manual_bbox is not None:
        min_lon, min_lat, max_lon, max_lat = map(float, manual_bbox.split(","))
        folium.Rectangle(
            bounds=[[min_lat, min_lon], [max_lat, max_lon]],
            color="red",
            fill=True,
            fill_opacity=0.1,
            tooltip="Manual bounding box",
        ).add_to(m)
        m.fit_bounds([[min_lat, min_lon], [max_lat, max_lon]])
else:
    drawn_bbox_layer = folium.FeatureGroup().add_to(m)
    Draw(
        feature_group=drawn_bbox_layer,
        export=False,
        show_geometry_on_click=False,
        draw_options={
            "polyline": False,
            "polygon": False,
            "circle": False,
            "marker": False,
            "circlemarker": False,
            "rectangle": True,
        }
        ).add_to(m)
    replace_previous_bbox = MacroElement()
    replace_previous_bbox.drawn_bbox_layer = drawn_bbox_layer
    replace_previous_bbox._template = Template("""
        {% macro script(this, kwargs) %}
        {{ this._parent.get_name() }}.on(L.Draw.Event.CREATED, function (event) {
            {{ this.drawn_bbox_layer.get_name() }}.clearLayers();
            {{ this.drawn_bbox_layer.get_name() }}.addLayer(event.layer);
        });
        {% endmacro %}
    """)
    replace_previous_bbox.add_to(m)

# data syntax: data[n]["parking_area_id"] or data[n]["geometry"]

# st.write(f"{data[1]}")

if filter_mode == "Draw on map":
    st.subheader("Draw a rectangle on the map to filter parking areas")

for area in data:
    folium.Polygon(
    locations=area["geometry"],
    color="blue",
    fill=True,
    fill_opacity=0.25,
    #tooltip=(f"Parking Area ID: {area['parking_area_id']}, Capacity: {area['capacity']}"),
    popup=(f"Name: {area['name']}, ID: {area['parking_area_id']}, Capacity: {area['capacity']}")
    ).add_to(m)

map_state = st_folium(m, width=725)

# Clicking on a parking area
if map_state.get("last_object_clicked") is not None:
    point = map_state["last_object_clicked"]
    st.write(f"Last clicked location: {point}")

if map_state.get("last_clicked") is not None:
    st.write(f"Last clicked location: {map_state['last_clicked']}")


# Results


drawing = map_state.get("last_active_drawing")
if filter_mode == "Draw on map" and drawing and drawing.get("geometry", {}).get("type") == "Polygon":
    ring = drawing["geometry"]["coordinates"][0]
    longitudes = [point[0] for point in ring]
    latitudes = [point[1] for point in ring]
    selected_bbox = (
        f"{min(longitudes)},{min(latitudes)},"
        f"{max(longitudes)},{max(latitudes)}"
    )
elif filter_mode == "Enter manually":
    selected_bbox = manual_bbox
else:
    selected_bbox = None

if selected_bbox is not None:
    first_page = filterParkingAreasByBoundingBox(selected_bbox, 1)
    total_pages = max(1, (first_page["count"] + PAGE_SIZE - 1) // PAGE_SIZE)

    if first_page["count"] == 0:
        st.info("No parking areas found in this bounding box.")
    else:
        PAGE_NUM = st.pagination(total_pages)
        page_data = (
            first_page
            if PAGE_NUM == 1
            else filterParkingAreasByBoundingBox(selected_bbox, PAGE_NUM)
        )
        st.dataframe(page_data["items"])
else:
    if filter_mode == "Draw on map":
        st.info("Draw a rectangle on the map to filter parking areas.")
