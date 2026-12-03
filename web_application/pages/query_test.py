import streamlit as st
import folium
import requests

from streamlit_folium import st_folium

PAGE_SIZE = 10
PAGE_NUM = 1

# Functions -----------
def extractParkingAreaInfo(data):
    extracted_info = []
    for area in data:
        extracted_info.append({"parking_area_id": area["parking_area_id"],
                               "geometry": [[lat, lon] for lon, lat in area["geom"]["coordinates"][0]]})
    return extracted_info

PAGE_NUM = st.pagination(10)

params = {
    "limit": PAGE_SIZE,
    "offset": ((PAGE_NUM - 1) * PAGE_SIZE)
}

try:
    response = requests.get(f"https://muudatabaseproject.onrender.com/api/v1/parking-areas/geometries")
    response.raise_for_status()
    data = response.json()
except requests.RequestException as exc:
    st.error(f"{exc}")

# st.write(f"{data[0]["geom"]["coordinates"][0][0]}")

data = extractParkingAreaInfo(data)
st.dataframe(data)

m = folium.Map(location=[18.209356,-67.141008], zoom_start=16)

# data syntax: data[n]["parking_area_id"] or data[n]["geometry"]

st.write(f"{data[1]["geometry"]}")

for area in data:
    folium.Polygon(
    locations=area["geometry"],
    color="blue",
    fill=True,
    fill_opacity=0.25).add_to(m)

st_data = st_folium(m, width=725)
