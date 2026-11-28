import streamlit as st
import folium

from streamlit_folium import st_folium
# streamlit run main.py
st.write("Lmao")

m = folium.Map(location=[18.209356, -67.141008], zoom_start=16)

folium.Polygon(
    locations=[
        [18.205, -67.145],
        [18.207, -67.135],
        [18.198, -67.132],
        [18.195, -67.142]
    ],
    color="blue",
    fill=True,
    fill_opacity=0.25).add_to(m)

# This renders the map
st_data = st_folium(m, width=725)

