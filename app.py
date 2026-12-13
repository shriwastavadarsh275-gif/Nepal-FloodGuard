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

# ================= CUSTOM UI DESIGN =================

st.markdown("""
<style>

/* Main background */
.stApp {
    background: linear-gradient(135deg, #071827 0%, #0B2538 55%, #102F40 100%);
    color: #EAF6FF;
}

/* Main content spacing */
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

/* Main headings */
h1, h2, h3 {
    color: #EAF6FF !important;
    font-weight: 750 !important;
    letter-spacing: -0.5px;
}

/* Paragraphs */
p, label, span {
    color: #D5E7F2;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #071522, #102C40);
    border-right: 1px solid #1D5267;
}

/* Buttons */
.stButton > button {
    background: linear-gradient(90deg, #00A6A6, #00C9A7);
    color: #041A25 !important;
    border: none;
    border-radius: 10px;
    padding: 0.65rem 1.2rem;
    font-weight: 700;
    transition: 0.25s;
}

.stButton > button:hover {
    background: linear-gradient(90deg, #00D4C0, #53E6C2);
    transform: translateY(-2px);
}

/* Metric cards */
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #12364B, #0D293B);
    border: 1px solid #236078;
    border-radius: 14px;
    padding: 18px;
    box-shadow: 0 5px 18px rgba(0,0,0,0.2);
}

/* Data tables */
[data-testid="stDataFrame"] {
    border: 1px solid #24546B;
    border-radius: 12px;
    overflow: hidden;
}

/* Expanders */
[data-testid="stExpander"] {
    background: #102D40;
    border: 1px solid #24546B;
    border-radius: 12px;
}

/* Input boxes */
.stSelectbox div[data-baseweb="select"] {
    background-color: #12364B;
    border-radius: 9px;
}

/* Horizontal separators */
hr {
    border-color: #24546B;
}

/* Info and success boxes */
[data-testid="stAlert"] {
    border-radius: 12px;
}

/* Links */
a {
    color: #39D9D0 !important;
}

</style>
""", unsafe_allow_html=True)

# ====================================================

# PROFESSIONAL HERO SECTION

col1, col2 = st.columns([1.2, 1])

with col1:
    st.markdown("""
    <h1 style="font-size:42px; color:#EAF6FF;">
    🌊 NEPAL FLOODGUARD
    </h1>
    <h3 style="color:#36D6C5;">
    Intelligent Flood Monitoring & Early Warning
    </h3>
    <p style="font-size:17px; color:#C5D8E5;">
    Monitoring upstream and downstream river conditions
    across the Rasuwa–Trishuli corridor.
    </p>
    """, unsafe_allow_html=True)

    st.markdown("### 🇳🇵 Protecting Communities Through Data")

with col2:
    st.image(
        "https://commons.wikimedia.org/wiki/Special:FilePath/Trisuli_River_in_Rasuwa.JPG",
        caption="Trishuli River, Rasuwa, Nepal",
        use_container_width=True
    )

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

# ================= MAIN DASHBOARD =================

st.markdown("---")
st.header("📊 FloodGuard Monitoring Dashboard")

st.caption(
    "An overview of the Rasuwa–Trishuli flood monitoring system."
)

# Overview metrics
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.metric(
        label="Monitoring Corridor",
        value="Rasuwa–Trishuli"
    )

with c2:
    st.metric(
        label="Primary Stations",
        value="02",
        help="Dhunche (upstream) and Betrawati (downstream)"
    )

with c3:
    st.metric(
        label="Data Sources",
        value="02",
        help="Open-Meteo Weather API and Flood API"
    )

with c4:
    st.metric(
        label="Monitoring Areas",
        value="03",
        help="Rasuwa, Trishuli and Nuwakot"
    )

# ==========================================
# STEP 2: LIVE DATA INTEGRATION
# ==========================================

st.markdown("---")
st.header("🌦️ Live Environmental Conditions")

dashboard_coords = {
    "Rasuwa": (28.1667, 85.3333),
    "Trishuli": (27.9167, 85.3167),
    "Nuwakot": (27.9167, 85.1667)
}

lat, lon = dashboard_coords[location]

@st.cache_data(ttl=900)
def fetch_dashboard_data(lat, lon):

    rainfall_url = "https://api.open-meteo.com/v1/forecast"

    rainfall_params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "precipitation",
        "forecast_days": 2,
        "timezone": "Asia/Kathmandu"
    }

    river_url = "https://flood-api.open-meteo.com/v1/flood"

    river_params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "river_discharge",
        "forecast_days": 7
    }

    rainfall_response = requests.get(
        rainfall_url, params=rainfall_params, timeout=20
    )

    river_response = requests.get(
        river_url, params=river_params, timeout=20
    )

    rainfall_response.raise_for_status()
    river_response.raise_for_status()

    return rainfall_response.json(), river_response.json()


try:

    with st.spinner("Fetching live forecast data..."):

        rain_live, river_live = fetch_dashboard_data(lat, lon)

    rainfall_values = rain_live["hourly"]["precipitation"][:24]

    next_24h_rain = sum(
        value for value in rainfall_values if value is not None
    )

    discharge_values = river_live["daily"]["river_discharge"]

    next_discharge = discharge_values[0]

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Next 24h Rainfall",
            f"{next_24h_rain:.1f} mm"
        )

    with col2:
        if next_discharge is not None:
            st.metric(
                "Modelled River Discharge",
                f"{next_discharge:.2f} m³/s"
            )
        else:
            st.metric("Modelled River Discharge", "Unavailable")

    with col3:
        st.metric(
            "Forecast Coverage",
            "7 Days"
        )

    st.success("Forecast data retrieved successfully.")

    st.caption(
        "Sources: Open-Meteo Weather API and Flood API. "
        "These are modelled estimates, not verified DHM gauge readings "
        "or official flood warnings."
    )

except Exception as error:

    st.warning(
        "Live forecast data is temporarily unavailable. "
        "Please try again later."
    )

    st.caption(f"Technical detail: {error}")

st.markdown("### 🛰️ System Modules")

m1, m2 = st.columns(2)

with m1:
    st.info(
        "**🌧️ Rainfall Intelligence**\n\n"
        "Retrieves forecast precipitation data "
        "for the selected monitoring location."
    )

    st.info(
        "**🌊 River Intelligence**\n\n"
        "Retrieves modelled river-discharge estimates "
        "through the Open-Meteo Flood API."
    )

with m2:
    st.info(
        "**🚨 Flood Signal Assessment**\n\n"
        "Screens rainfall and discharge trends "
        "for potential flood-related signals."
    )

    st.info(
        "**🌍 Flood Impact Intelligence**\n\n"
        "Displays potentially important settlements, "
        "roads and infrastructure in the corridor."
    )

st.caption(
    "Prototype dashboard. Modelled data and screening results "
    "are not official flood warnings."
)

st.markdown("---")

# ==================================================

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

# UPSTREAM-DOWNSTREAM FLOOD INTELLIGENCE

st.markdown("---")
st.header("🌊 Upstream–Downstream Flood Intelligence")

st.write(
    "Comparing modelled river discharge and rainfall "
    "between Dhunche (upstream) and Betrawati (downstream)."
)

upstream = dhm_stations[2]
downstream = dhm_stations[3]


def fetch_station_discharge(station):

    data = get_river_data(
        station["latitude"],
        station["longitude"]
    )

    if data and "daily" in data:
        return data["daily"]

    return None


def fetch_station_rainfall(station):

    data = get_rainfall_data(
        station["latitude"],
        station["longitude"]
    )

    if data and "hourly" in data:
        return data["hourly"]

    return None


if st.button("Analyse Upstream–Downstream Conditions"):

    with st.spinner("Analysing both monitoring locations..."):

        up_river = fetch_station_discharge(upstream)
        down_river = fetch_station_discharge(downstream)

        up_rain = fetch_station_rainfall(upstream)
        down_rain = fetch_station_rainfall(downstream)

    if all([up_river, down_river, up_rain, down_rain]):

        up_values = up_river.get("river_discharge", [])
        down_values = down_river.get("river_discharge", [])

        up_rain_values = up_rain.get("precipitation", [])
        down_rain_values = down_rain.get("precipitation", [])

        if up_values and down_values:

            up_flow = up_values[0]
            down_flow = down_values[0]

            col1, col2 = st.columns(2)

            with col1:
                st.subheader("Upstream: Dhunche")
                st.metric(
                    "Modelled discharge",
                    f"{up_flow} m³/s"
                )

                st.metric(
                    "Next 24h rainfall",
                    f"{sum(up_rain_values[:24]):.1f} mm"
                )

            with col2:
                st.subheader("Downstream: Betrawati")
                st.metric(
                    "Modelled discharge",
                    f"{down_flow} m³/s"
                )

                st.metric(
                    "Next 24h rainfall",
                    f"{sum(down_rain_values[:24]):.1f} mm"
                )

            st.markdown("---")
            st.subheader("Discharge Comparison")

            comparison = pd.DataFrame({
                "Location": ["Dhunche", "Betrawati"],
                "Modelled discharge (m³/s)": [
                    up_flow,
                    down_flow
                ]
            })

            st.bar_chart(
                comparison.set_index("Location")
            )

            if len(up_values) > 1 and len(down_values) > 1:

                up_change = up_values[1] - up_values[0]
                down_change = down_values[1] - down_values[0]

                st.subheader("Trend Analysis")

                st.write(
                    f"Dhunche next-day discharge change: "
                    f"{up_change:.2f} m³/s"
                )

                st.write(
                    f"Betrawati next-day discharge change: "
                    f"{down_change:.2f} m³/s"
                )

                if up_change > 0 and down_change > 0:
                    st.warning(
                        "Both modelled locations show an increasing "
                        "discharge trend. Further monitoring is advised."
                    )

                elif up_change > 0:
                    st.warning(
                        "Upstream modelled discharge is increasing. "
                        "Monitor downstream conditions."
                    )

                else:
                    st.success(
                        "No simultaneous increasing discharge trend "
                        "is indicated by these modelled values."
                    )

            st.caption(
                "Prototype analysis only. Open-Meteo values are "
                "modelled estimates, not verified DHM gauge readings. "
                "This is not an official flood warning."
            )

        else:
            st.warning("Insufficient river data for comparison.")

    else:
        st.error(
            "Some data sources are unavailable. "
            "Please try again later."
        )

# FLOOD SIGNAL ASSESSMENT ENGINE

st.markdown("---")
st.header("🚨 Flood Signal Assessment")

st.write(
    "Analyses forecast rainfall and modelled river discharge "
    "to identify potential flood-related warning signals."
)

if st.button("Run Flood Signal Assessment"):

    with st.spinner("Analysing rainfall and river conditions..."):

        stations = {
            "Upstream - Dhunche": (28.098163, 85.318589),
            "Downstream - Betrawati": (27.97009, 85.18295)
        }

        results = []

        for name, (lat, lon) in stations.items():

            river = get_river_data(lat, lon)
            rain = get_rainfall_data(lat, lon)

            if not river or not rain:
                results.append({
                    "Station": name,
                    "Status": "Insufficient Data"
                })
                continue

            discharge = river.get("daily", {}).get(
                "river_discharge", []
            )

            rainfall = rain.get("hourly", {}).get(
                "precipitation", []
            )

            if len(discharge) < 2 or not rainfall:
                results.append({
                    "Station": name,
                    "Status": "Insufficient Data"
                })
                continue

            current_flow = discharge[0]
            next_flow = discharge[1]

            next_24h_rain = sum(
                value for value in rainfall[:24]
                if value is not None
            )

            if current_flow is None or next_flow is None:
                results.append({
                    "Station": name,
                    "Status": "Insufficient Data"
                })
                continue

            if current_flow > 0:
                flow_change = (
                    (next_flow - current_flow)
                    / current_flow
                ) * 100
            else:
                flow_change = 0

            signals = []

            # Demonstration thresholds only
            if next_24h_rain >= 50:
                signals.append("High forecast rainfall")

            if flow_change >= 20:
                signals.append("Rising modelled discharge")

            if len(signals) == 2:
                status = "HIGH SIGNAL"
            elif len(signals) == 1:
                status = "MODERATE SIGNAL"
            else:
                status = "LOW SIGNAL"

            results.append({
                "Station": name,
                "24h Rainfall (mm)": round(next_24h_rain, 1),
                "Discharge Change (%)": round(flow_change, 1),
                "Status": status,
                "Detected Signals": ", ".join(signals) or "None"
            })

    result_df = pd.DataFrame(results)

    st.subheader("Assessment Results")
    st.dataframe(result_df, use_container_width=True)

    for result in results:

        if result["Status"] == "HIGH SIGNAL":
            st.error(
                f"{result['Station']}: HIGH SIGNAL"
            )

        elif result["Status"] == "MODERATE SIGNAL":
            st.warning(
                f"{result['Station']}: MODERATE SIGNAL"
            )

        elif result["Status"] == "LOW SIGNAL":
            st.success(
                f"{result['Station']}: LOW SIGNAL"
            )

        else:
            st.info(
                f"{result['Station']}: Insufficient data"
            )

    st.caption(
        "Prototype screening only. Thresholds are illustrative, "
        "not calibrated flood-warning thresholds. "
        "Data are modelled forecasts, not verified DHM observations. "
        "This is not an official flood warning."
    )

# DATA CONFIDENCE SYSTEM

st.markdown("---")
st.header("📡 Data Availability & Confidence")

st.write(
    "Checks whether rainfall and river-discharge inputs "
    "are available for both monitoring stations."
)

if st.button("Check Data Availability"):

    stations = {
        "Upstream - Dhunche": (28.098163, 85.318589),
        "Downstream - Betrawati": (27.97009, 85.18295)
    }

    confidence_results = []

    for name, (lat, lon) in stations.items():

        river = get_river_data(lat, lon)
        rain = get_rainfall_data(lat, lon)

        river_ok = bool(
            river
            and river.get("daily", {}).get("river_discharge")
            and any(
                x is not None
                for x in river["daily"]["river_discharge"]
            )
        )

        rain_ok = bool(
            rain
            and rain.get("hourly", {}).get("precipitation")
            and any(
                x is not None
                for x in rain["hourly"]["precipitation"]
            )
        )

        available = int(river_ok) + int(rain_ok)

        if available == 2:
            status = "Both inputs available"
            confidence = "HIGH DATA AVAILABILITY"

        elif available == 1:
            status = "One input missing"
            confidence = "PARTIAL DATA"

        else:
            status = "Both inputs unavailable"
            confidence = "INSUFFICIENT DATA"

        confidence_results.append({
            "Monitoring Station": name,
            "River Data": "Available" if river_ok else "Missing",
            "Rainfall Data": "Available" if rain_ok else "Missing",
            "Data Status": status,
            "Availability": confidence
        })

    confidence_df = pd.DataFrame(confidence_results)

    st.dataframe(
        confidence_df,
        use_container_width=True
    )

    st.info(
        "Data availability is not the same as prediction accuracy. "
        "These are modelled API inputs, not verified local gauge readings."
    )

# FLOOD IMPACT INTELLIGENCE

st.markdown("---")
st.header("🌍 Flood Impact Intelligence")

st.write(
    "Explore potentially exposed settlements, roads and "
    "critical infrastructure along the Rasuwa–Trishuli corridor."
)

impact_assets = [
    {
        "Location": "Syabrubesi",
        "Asset Type": "Settlement",
        "Monitoring Area": "Upstream",
        "Importance": "High"
    },
    {
        "Location": "Dhunche",
        "Asset Type": "Settlement",
        "Monitoring Area": "Upstream",
        "Importance": "High"
    },
    {
        "Location": "Betrawati",
        "Asset Type": "Settlement",
        "Monitoring Area": "Downstream",
        "Importance": "High"
    },
    {
        "Location": "Trishuli–Dhunche Road",
        "Asset Type": "Road",
        "Monitoring Area": "Upstream",
        "Importance": "High"
    },
    {
        "Location": "Pasang Lhamu Highway",
        "Asset Type": "Road",
        "Monitoring Area": "Corridor",
        "Importance": "High"
    },
    {
        "Location": "Trishuli River Crossing",
        "Asset Type": "Infrastructure",
        "Monitoring Area": "Downstream",
        "Importance": "High"
    }
]

impact_df = pd.DataFrame(impact_assets)

selected_area = st.selectbox(
    "Select monitoring area",
    ["All Areas", "Upstream", "Downstream", "Corridor"]
)

if selected_area != "All Areas":
    filtered_assets = impact_df[
        (impact_df["Monitoring Area"] == selected_area) |
        (impact_df["Monitoring Area"] == "Corridor")
    ]
else:
    filtered_assets = impact_df

st.subheader("Potentially Exposed Assets")

st.dataframe(
    filtered_assets,
    use_container_width=True
)

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Listed Locations", len(filtered_assets))

with col2:
    st.metric(
        "Settlements",
        len(filtered_assets[
            filtered_assets["Asset Type"] == "Settlement"
        ])
    )

with col3:
    st.metric(
        "Roads",
        len(filtered_assets[
            filtered_assets["Asset Type"] == "Road"
        ])
    )

st.info(
    "Demonstration asset inventory only. "
    "These locations are not confirmed to be inside flood inundation zones. "
    "Actual exposure requires verified GIS flood maps and local infrastructure data."
)

# GEOGRAPHIC IMPACT MAP

st.markdown("---")
st.header("🗺️ Rasuwa–Trishuli Monitoring Map")

map_data = pd.DataFrame({
    "Location": [
        "Syabrubesi",
        "Dhunche",
        "Betrawati"
    ],
    "lat": [
        28.1667,
        28.098163,
        27.97009
    ],
    "lon": [
        85.3333,
        85.318589,
        85.18295
    ]
})

st.map(
    map_data,
    latitude="lat",
    longitude="lon",
    size=100
)

st.caption(
    "Illustrative monitoring locations. "
    "Map markers do not represent verified flood boundaries."
)

# ==========================================
# STEP 3: INTELLIGENT FLOOD RISK ASSESSMENT
# ==========================================

st.markdown("---")
st.header("🚨 Intelligent Flood Risk Assessment")

st.write(
    "Analyses forecast rainfall and modelled river discharge "
    "to identify potential flood-related signals."
)

risk_locations = {
    "Rasuwa": (28.1667, 85.3333),
    "Trishuli": (27.9167, 85.3167),
    "Nuwakot": (27.9167, 85.1667)
}

if st.button("Run Flood Risk Assessment"):

    lat, lon = risk_locations[location]

    try:
        # Fetch rainfall forecast
        rain_response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "hourly": "precipitation",
                "forecast_days": 2,
                "timezone": "Asia/Kathmandu"
            },
            timeout=20
        )

        rain_response.raise_for_status()
        rain_data = rain_response.json()

        # Fetch river discharge forecast
        river_response = requests.get(
            "https://flood-api.open-meteo.com/v1/flood",
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "river_discharge",
                "forecast_days": 7
            },
            timeout=20
        )

        river_response.raise_for_status()
        river_data = river_response.json()

        rainfall_values = (
            rain_data.get("hourly", {}).get("precipitation", [])
        )

        discharge_values = (
            river_data.get("daily", {}).get("river_discharge", [])
        )

        if not rainfall_values or len(discharge_values) < 2:
            st.warning("Insufficient forecast data for assessment.")

        else:
            # Next 24-hour rainfall
            rainfall_24h = sum(
                value for value in rainfall_values[:24]
                if value is not None
            )

            # Compare first two daily discharge estimates
            current_discharge = discharge_values[0]
            next_discharge = discharge_values[1]

            if current_discharge is not None and next_discharge is not None:

                if current_discharge > 0:
                    discharge_change = (
                        (next_discharge - current_discharge)
                        / current_discharge
                    ) * 100
                else:
                    discharge_change = None

                # Illustrative screening thresholds
                risk_score = 0

                if rainfall_24h >= 100:
                    risk_score += 2
                elif rainfall_24h >= 50:
                    risk_score += 1

                if discharge_change is not None:
                    if discharge_change >= 50:
                        risk_score += 2
                    elif discharge_change >= 20:
                        risk_score += 1

                if risk_score >= 3:
                    risk_status = "HIGH SIGNAL"
                elif risk_score >= 1:
                    risk_status = "MODERATE SIGNAL"
                else:
                    risk_status = "LOW SIGNAL"

                st.session_state["floodguard_risk_status"] = risk_status     

                # Display results
                st.subheader("Assessment Results")

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Next 24h Rainfall",
                    f"{rainfall_24h:.1f} mm"
                )

                col2.metric(
                    "Current Modelled Discharge",
                    f"{current_discharge:.2f} m³/s"
                )

                if discharge_change is not None:
                    col3.metric(
                        "Discharge Change",
                        f"{discharge_change:+.1f}%"
                    )
                else:
                    col3.metric(
                        "Discharge Change",
                        "Unavailable"
                    )

                if risk_status == "HIGH SIGNAL":
                    st.error(f"🚨 {risk_status}")

                elif risk_status == "MODERATE SIGNAL":
                    st.warning(f"⚠️ {risk_status}")

                else:
                    st.success(f"✅ {risk_status}")

                st.write("### Why was this signal generated?")

                st.write(
                    f"- Rainfall forecast: {rainfall_24h:.1f} mm"
                )

                if discharge_change is not None:
                    st.write(
                        f"- Modelled discharge change: "
                        f"{discharge_change:+.1f}%"
                    )
                else:
                    st.write("- Discharge trend: unavailable")

                st.info(
                    "This is an experimental rule-based screening "
                    "prototype. Thresholds are illustrative, not "
                    "scientifically calibrated flood-warning levels. "
                    "Modelled data is not an official DHM warning."
                )

            else:
                st.warning("River discharge values are incomplete.")

    except requests.RequestException as error:
        st.error(f"Could not complete assessment: {error}")


# ==========================================
# STEP 4: COMMUNITY ALERT & PREPAREDNESS
# ==========================================

st.markdown("---")

st.header("📢 Community Alert & Preparedness")

st.write(
    "Practical preparedness guidance for communities "
    "along the Rasuwa–Trishuli monitoring corridor."
)

current_risk = st.session_state.get(
    "floodguard_risk_status",
    "NOT ASSESSED"
)

st.subheader("Current Assessment Status")

if current_risk == "HIGH SIGNAL":

    st.error("🚨 HIGH SIGNAL — Increased preparedness recommended.")

    st.markdown("""
    **Recommended precautions:**

    - Follow official DHM flood warnings.
    - Avoid riverbanks and flood-prone areas.
    - Keep important documents and medicines ready.
    - Prepare an emergency evacuation plan.
    - Move to safer ground if instructed by authorities.
    """)

elif current_risk == "MODERATE SIGNAL":

    st.warning("⚠️ MODERATE SIGNAL — Stay alert.")

    st.markdown("""
    **Recommended precautions:**

    - Monitor official weather and flood updates.
    - Avoid unnecessary travel near rivers.
    - Keep emergency supplies ready.
    - Inform family members about possible risks.
    - Watch for sudden changes in river conditions.
    """)

elif current_risk == "LOW SIGNAL":

    st.success("✅ LOW SIGNAL — Continue monitoring.")

    st.markdown("""
    **Recommended precautions:**

    - Continue monitoring weather conditions.
    - Keep emergency contact information accessible.
    - Stay informed about official warnings.
    - Remember that low signal does not mean zero risk.
    """)

else:

    st.info(
        "Run Flood Risk Assessment first to generate "
        "a preliminary preparedness status."
    )

st.markdown("---")

st.subheader("🏘️ Community Monitoring Areas")

community_data = pd.DataFrame({
    "Community": [
        "Syabrubesi",
        "Dhunche",
        "Betrawati"
    ],
    "Monitoring Zone": [
        "Upstream",
        "Upstream",
        "Downstream"
    ],
    "Preparedness Focus": [
        "Riverbank awareness",
        "Rainfall and river monitoring",
        "Downstream flood awareness"
    ]
})

st.dataframe(
    community_data,
    use_container_width=True,
    hide_index=True
)

st.markdown("---")

st.subheader("🇳🇵 Official Information")

st.write(
    "Always verify flood warnings and safety instructions "
    "through Nepal's Department of Hydrology and Meteorology."
)

st.link_button(
    "Open Official DHM Website",
    "https://dhm.gov.np/"
)

st.caption(
    "Nepal FloodGuard provides experimental preparedness "
    "guidance. It does not issue official evacuation orders "
    "or replace government emergency warnings."
)

# COMMUNITY EMERGENCY PREPAREDNESS

st.markdown("---")

st.header("🛡️ Community Emergency Preparedness")

st.write(
    "Practical safety guidance for communities "
    "along the Rasuwa–Trishuli corridor."
)

tab1, tab2, tab3 = st.tabs([
    "🌧️ Before a Flood",
    "🚨 During a Flood",
    "🏠 After a Flood"
])

with tab1:
    st.subheader("Prepare in Advance")

    st.checkbox("Prepare an emergency bag with essential supplies.")
    st.checkbox("Keep drinking water and dry food ready.")
    st.checkbox("Charge mobile phones and power banks.")
    st.checkbox("Identify a safe higher-ground location.")
    st.checkbox("Keep important documents in waterproof bags.")

with tab2:
    st.subheader("Stay Safe During a Flood")

    st.warning("Never enter floodwater or attempt to cross a flooded river.")

    st.checkbox("Move to higher ground when instructed by authorities.")
    st.checkbox("Stay away from riverbanks and bridges.")
    st.checkbox("Follow official government warnings.")
    st.checkbox("Help children, elderly people and people with disabilities.")
    st.checkbox("Avoid touching electrical equipment in flooded areas.")

with tab3:
    st.subheader("After a Flood")

    st.checkbox("Return home only when authorities say it is safe.")
    st.checkbox("Avoid damaged bridges and roads.")
    st.checkbox("Do not drink untreated floodwater.")
    st.checkbox("Stay away from fallen electrical wires.")
    st.checkbox("Report damaged infrastructure to local authorities.")

st.markdown("---")

st.subheader("📢 Official Emergency Information")

st.write(
    "For verified weather forecasts, flood bulletins "
    "and official warnings, consult Nepal's Department "
    "of Hydrology and Meteorology."
)

st.link_button(
    "Visit Official DHM Website",
    "https://dhm.gov.np/"
)

st.caption(
    "Nepal FloodGuard provides experimental preparedness "
    "guidance. Always follow official emergency instructions."
)