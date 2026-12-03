"""Landing page for the MUU Data Portal."""

import streamlit as st


st.title("MUU Data Portal")
st.header("Vehicle Tracking & Geospatial Analytics")
st.write(
    "Explore transportation infrastructure, vehicle locations, historical "
    "routes, and mobility data through an interactive platform."
)
st.caption("Interactive maps • REST API • Geospatial data")
st.divider()

st.subheader("Explore the platform")

# Each feature links to its existing Streamlit page.
features = [
    (
        "🅿️ Parking Areas",
        "Explore parking locations and capacities. Draw a bounding box or "
        "enter coordinates to filter parking areas on the map and table.",
        "pages/parking_area.py",
        "Explore parking areas",
    ),
    (
        "🛣️ Road Segments",
        "Visualize road geometries, street names, and speed limits. Filter "
        "the map and matching table using a geographic bounding box.",
        "pages/road_segments.py",
        "Explore road segments",
    ),
    (
        "📍 Latest Location Pings",
        "Display each vehicle's most recently recorded location, including "
        "its ID, plate number, ping ID, timestamp, and speed. Apply a bounding "
        "box to filter the latest locations.",
        "pages/location_pings.py",
        "View latest locations",
    ),
    (
        "🧭 Vehicle Breadcrumb",
        "Select a vehicle and a time range to visualize its historical "
        "location pings, travel path, and associated trip IDs.",
        "pages/vehicle_breadcrumb.py",
        "Explore vehicle history",
    ),
]

# Arrange the four map features in two rows of two cards.
for start in range(0, len(features), 2):
    columns = st.columns(2)
    for column, feature in zip(columns, features[start:start + 2]):
        title, description, page, label = feature
        with column:
            with st.container(border=True):
                st.subheader(title)
                st.write(description)
                st.page_link(page, label=label, icon="➡️")

# The analytics feature occupies a full-width card.
with st.container(border=True):
    st.subheader("📊 Daily Ping Count")
    st.write(
        "Analyze tracking activity with a chart of the number of location "
        "pings recorded per day in the project dataset."
    )
    st.page_link(
        "pages/daily_ping_count.py",
        label="View daily ping analytics",
        icon="➡️",
    )

st.divider()
st.subheader("How to use the maps")
st.markdown(
    """
1. Open a map feature from the sidebar or a shortcut above.
2. Zoom and pan to explore the geographic area.
3. Draw a bounding box or enter coordinates on pages that support bbox filtering.
4. Apply the selection using the page's controls.
5. Select a map feature to view its details, and inspect the corresponding table.
"""
)

st.divider()
st.subheader("System architecture")
st.write(
    "The frontend obtains project data through the REST API. The API "
    "handles database operations, while PostgreSQL and PostGIS store the "
    "project's relational and spatial data."
)

frontend, api, database = st.columns(3)
with frontend:
    with st.container(border=True):
        st.markdown("**🖥️ Streamlit**")
        st.caption("Frontend · Maps and analytics")
with api:
    with st.container(border=True):
        st.markdown("**⚙️ FastAPI**")
        st.caption("REST API · Application operations")
with database:
    with st.container(border=True):
        st.markdown("**🗄️ PostgreSQL / PostGIS**")
        st.caption("Database · Relational and spatial data")

st.divider()
st.caption("University of Puerto Rico – Mayagüez Campus")
st.caption("ICOM 5016")
