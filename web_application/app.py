import streamlit as st

from views.road_segments import show_road_segments


st.set_page_config(
    page_title="Car Tracking",
    page_icon="🚗",
    layout="wide",
)

show_road_segments()