import streamlit as st

st.set_page_config(page_title="MUU Data Portal")

landing_page = st.Page("pages/landing_page.py", title="Home")
login_page = st.Page("pages/home_page.py", title="Log In", default=True)
content_pages = [
    st.Page("pages/parking_area.py", title="Parking Areas"),
    st.Page("pages/road_segments.py", title="Road Segments"),
    st.Page("pages/location_pings.py", title="Location Pings"),
    st.Page("pages/vehicle_breadcrumb.py", title="Vehicle Breadcrumb"),
    st.Page("pages/daily_ping_count.py", title="Daily Ping Count"),
]
signup_page = st.Page("pages/sign_up.py", title="Sign Up", url_path="signup")

if st.session_state.get("logged_in", False):
    username = st.session_state.get("username")
    if username:
        st.sidebar.subheader(username)
    st.navigation([landing_page, *content_pages], position="sidebar").run()
else:
    st.navigation(
        [landing_page, login_page, *content_pages, signup_page],
        position="hidden",
    ).run()