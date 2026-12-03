import streamlit as st

st.set_page_config(page_title="MUU Data Portal")

pages = [
    st.Page("pages/landing_page.py", title="Home"),
    st.Page("pages/home_page.py", title="Log In", default=True),
    st.Page("pages/parking_area.py", title="Parking Areas"),
    st.Page("pages/road_segments.py", title="Road Segments"),
    st.Page("pages/location_pings.py", title="Location Pings"),
    st.Page("pages/vehicle_breadcrumb.py", title="Vehicle Breadcrumb"),
    st.Page("pages/daily_ping_count.py", title="Daily Ping Count"),
    st.Page("pages/sign_up.py", title="Sign Up", url_path="signup"),
]

if st.session_state.get("logged_in", False):
    st.navigation(pages, position="sidebar").run()
else:
    st.navigation(pages, position="hidden").run()