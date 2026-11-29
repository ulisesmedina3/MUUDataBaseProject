import streamlit as st
import folium
import requests

from streamlit_folium import st_folium

PAGE_SIZE = 10
PAGE_NUM = 1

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

st.write(f"{data[0]["geom"]["coordinates"][0][0]}")
data = [
    {"parking_area_id": data[0]["parking_area_id"], "geometry": data[0]["geom"]["coordinates"][0]},
    {"parking_area_id": data[1]["parking_area_id"], "geometry": data[1]["geom"]["coordinates"][0]},
    {"parking_area_id": data[2]["parking_area_id"], "geometry": data[2]["geom"]["coordinates"][0]}]
# st.write(f"{data[0]["geom"]["coordinates"][0][0]}")
st.dataframe(data)

