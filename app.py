import streamlit as st
import pandas as pd
import requests
from datetime import datetime

# PAGE CONFIGURATION
st.set_page_config(
    page_title="Nepal FloodGuard",
    page_icon="🌊",
    layout="wide"
)

# HEADER
st.title("🌊 NEPAL FLOODGUARD")
st.subheader("AI-Assisted Flood Early Warning System")
st.markdown("---")

st.info(
    "Monitoring rainfall and river discharge to identify "
    "potential flood-related anomalies."
)

# LOCATION
st.sidebar.header("Monitoring Location")

location = st.sidebar.selectbox(
    "Select monitoring region",
    ["Rasuwa", "Trishuli", "Nuwakot"]
)

# OPEN-METEO FLOOD API
def get_river_data(latitude, longitude):

    url = "https://flood-api.open-meteo.com/v1/flood"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "river_discharge",
        "forecast_days": 7
    }

    try:
        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
        return response.json()

    except requests.RequestException as error:
        st.error(f"Could not retrieve river data: {error}")
        return None


# DEMONSTRATION COORDINATES
locations = {
    "Rasuwa": (28.1667, 85.3333),
    "Trishuli": (27.9167, 85.3167),
    "Nuwakot": (27.9167, 85.1667)
}

latitude, longitude = locations[location]

st.header(f"River Monitoring: {location}")

if st.button("Fetch Live River Data"):

    with st.spinner("Retrieving river discharge data..."):

        data = get_river_data(latitude, longitude)

    if data and "daily" in data:

        daily = data["daily"]

        if daily.get("river_discharge"):

            df = pd.DataFrame({
                "Date": daily["time"],
                "River Discharge (m³/s)": daily["river_discharge"]
            })

            st.success("River data retrieved successfully!")

            st.dataframe(df, use_container_width=True)

            st.line_chart(
                df.set_index("Date")["River Discharge (m³/s)"]
            )

            st.caption(
                "Source: Open-Meteo Flood API. "
                "Values are modelled river-discharge estimates, "
                "not direct local gauge measurements."
            )

        else:
            st.warning("No river discharge data returned.")

    else:
        st.warning("River data is currently unavailable.")

st.markdown("---")

st.caption(
    f"Nepal FloodGuard | Last page update: "
    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)

# RAINFALL INTELLIGENCE

st.markdown("---")
st.header("🌧️ Rainfall Intelligence")

def get_rainfall_data(latitude, longitude):

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "precipitation",
        "forecast_days": 3,
        "timezone": "Asia/Kathmandu"
    }

    try:
        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
        return response.json()

    except requests.RequestException as error:
        st.error(f"Rainfall data error: {error}")
        return None


if st.button("Fetch Rainfall Forecast"):

    with st.spinner("Fetching rainfall forecast..."):

        rain_data = get_rainfall_data(latitude, longitude)

    if rain_data and "hourly" in rain_data:

        rain_df = pd.DataFrame({
            "Time": rain_data["hourly"]["time"],
            "Rainfall (mm)": rain_data["hourly"]["precipitation"]
        })

        st.success("Rainfall forecast retrieved!")

        st.dataframe(
            rain_df.head(24),
            use_container_width=True
        )

        st.line_chart(
            rain_df.set_index("Time")["Rainfall (mm)"].head(24)
        )

        st.caption(
            "Source: Open-Meteo Weather Forecast API. "
            "Forecast values are model estimates, not rain-gauge observations."
        )

    else:
        st.warning("Rainfall forecast unavailable.")

# OFFICIAL DHM STATION MONITORING

st.markdown("---")
st.header("🇳🇵 Official DHM River Stations")

st.write(
    "Monitor official hydrological stations along "
    "the Rasuwa–Trishuli corridor."
)

dhm_stations = [
    {
        "name": "Bhote Koshi at Syabrubesi",
        "id": "446.25",
        "latitude": 28.16594,
        "longitude": 85.34278,
        "role": "Upstream tributary",
        "url": "https://dhm.gov.np/hydrology/"
    },
    {
        "name": "Langtang Khola at Syabrubesi",
        "id": "446.2",
        "latitude": 28.16328,
        "longitude": 85.34443,
        "role": "Upstream tributary",
        "url": "https://dhm.gov.np/hydrology/"
    },
    {
        "name": "Trishuli Khola at Dhunche",
        "id": "446.3",
        "latitude": 28.098163,
        "longitude": 85.318589,
        "role": "Upstream monitoring",
        "url": "https://dhm.gov.np/hydrology/hms-Single/4657"
    },
    {
        "name": "Trishuli at Betrawati",
        "id": "447",
        "latitude": 27.97009,
        "longitude": 85.18295,
        "role": "Downstream monitoring",
        "url": "https://dhm.gov.np/hydrology/hms-Single/52"
    }
]

for station in dhm_stations:

    with st.expander(
        f"{station['name']} | Station {station['id']}"
    ):

        st.write("Role:", station["role"])

        st.write(
            "Coordinates:",
            station["latitude"],
            station["longitude"]
        )

        st.link_button(
            "Open Official DHM Station",
            station["url"]
        )

        st.caption(
            "Official station location verified. "
            "Live observation integration is not yet verified."
        )

