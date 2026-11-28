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
    response = requests.get(f"https://muudatabaseproject.onrender.com/api/v1/parking-areas",
                            params=params)
    response.raise_for_status()
    data = response.json()
except requests.RequestException as exc:
    st.error(f"{exc}")

st.dataframe(data["items"])
st.code(data["geom"])

