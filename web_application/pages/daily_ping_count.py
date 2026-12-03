
import pandas as pd
import requests
import streamlit as st


# REST API endpoint for retrieving daily ping counts.
API_URL = (
    "https://muudatabaseproject.onrender.com"
    "/api/v1/location-pings/daily-count"
)


st.title("Daily Ping Count")

st.caption(
    "This dataset summarizes the total number of vehicle "
    "location pings recorded per day. The chart provides a "
    "visual representation of data collection activity over "
    "time, allowing you to identify trends, fluctuations, "
    "and periods of increased or decreased reporting activity."
)

st.write("")
st.write("")

st.write(
    "Visualize the number of vehicle location pings "
    "registered per day."
)


# ---------------------------------------------------------
# 1. RETRIEVE DATA FROM THE REST API
# ---------------------------------------------------------

try:
    response = requests.get(API_URL, timeout=60)
    response.raise_for_status()

    data = response.json()

except (requests.RequestException, ValueError) as error:
    st.error(f"Unable to retrieve daily ping counts: {error}")
    st.stop()


# ---------------------------------------------------------
# 2. PREPARE THE DATA
# ---------------------------------------------------------

items = data.get("items", [])

# Verify that the API returned records.
if not items:
    st.info("No location pings have been registered.")
    st.stop()

# Convert the API response into a DataFrame.
df = pd.DataFrame(items)

# Sort records chronologically.
df = df.sort_values("date")


# ---------------------------------------------------------
# 3. DISPLAY SUMMARY METRICS
# ---------------------------------------------------------

col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        "Total Pings",
        f"{df['ping_count'].sum():,}",
    )

with col2:
    st.metric(
        "Days Recorded",
        len(df),
    )

with col3:
    st.metric(
        "Daily Average",
        f"{df['ping_count'].mean():,.2f}",
    )


# ---------------------------------------------------------
# 4. DISPLAY DAILY PING COUNT CHART
# ---------------------------------------------------------

st.subheader("Registered Pings per Day")

st.bar_chart(
    df,
    x="date",
    y="ping_count",
)

st.caption("Dates are displayed in UTC.")


# ---------------------------------------------------------
# 5. DISPLAY DAILY PING COUNT TABLE
# ---------------------------------------------------------

st.subheader("Daily Ping Records")

st.dataframe(
    df.rename(
        columns={
            "date": "Date",
            "ping_count": "Registered Pings",
        }
    ),
    hide_index=True,
    use_container_width=True,
)
