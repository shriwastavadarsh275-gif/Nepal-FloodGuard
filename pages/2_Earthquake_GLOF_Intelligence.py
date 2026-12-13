import socket
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from nepal_quake.config import Config as QuakeConfig
from nepal_quake.db import QuakeDB
from nepal_quake.lakes import load_lakes
from nepal_quake.monitor import poll_once
from nepal_quake.webmap import serve

st.set_page_config(page_title="Earthquake & GLOF Intelligence | Nepal FloodGuard", page_icon="🌏", layout="wide")

# Visual treatment only: original earthquake screening calculations and lake data are not modified.
st.markdown("""
<style>
.stApp {background: radial-gradient(circle at 12% 0%, #12364a 0, #071827 48%, #06111d 100%); color:#e8f3fb;}
.block-container {padding-top:2rem; max-width:1500px;}
.hero {padding:1.7rem 2rem; border:1px solid #24556b; border-radius:18px; background:linear-gradient(120deg,rgba(13,52,73,.96),rgba(10,27,46,.96)); margin-bottom:1.2rem;}
.hero h1 {font-size:2.15rem; margin:0 0 .45rem 0; color:#f1f8ff;}
.hero p {color:#b9d1df; margin:0; font-size:1.03rem;}
.kicker {letter-spacing:.14em; font-size:.72rem; color:#5dd6d0; font-weight:700; margin-bottom:.5rem;}
.panel {padding:1rem 1.2rem; border:1px solid #244c61; border-radius:14px; background:rgba(17,43,62,.8); margin:.5rem 0 1rem;}
div[data-testid="stMetric"] {background:rgba(16,48,68,.9); border:1px solid #24566d; padding:14px 16px; border-radius:14px;}
</style>
""", unsafe_allow_html=True)

st.markdown("""<div class='hero'><div class='kicker'>NEPAL FLOODGUARD · DISASTER INTELLIGENCE</div>
<h1>🌏 Earthquake & Glacial Lake Intelligence</h1>
<p>Monitor earthquake activity across Nepal and the surrounding Himalaya, inspect the 47-lake source inventory, and run transparent shaking-based screening scenarios.</p></div>""", unsafe_allow_html=True)

st.warning("Screening only — this module does not predict earthquakes or glacial-lake outbursts, and it is not an official warning service. Follow the National Earthquake Monitoring & Research Center, DHM and relevant authorities.")

@st.cache_resource
def get_resources():
    cfg = QuakeConfig(db_path=Path("nepal_quakes.db"), host="127.0.0.1", port=0)
    db = QuakeDB(cfg.db_path)
    lakes = load_lakes()
    # Reuse the supplied module's own Leaflet map + API routes on a free local port.
    server = serve(db, cfg, background=True)
    port = server.server_address[1]
    return cfg, db, lakes, server, f"http://127.0.0.1:{port}/"

cfg, db, lakes, map_server, map_url = get_resources()

left, right = st.columns([1, 3])
with left:
    st.markdown("<div class='panel'><b>LIVE CATALOG UPDATE</b><br><span style='color:#b9d1df'>Fetch recent events from the earthquake catalogs used by the supplied package.</span></div>", unsafe_allow_html=True)
    if st.button("↻ Fetch recent earthquakes", type="primary", use_container_width=True):
        with st.spinner("Checking earthquake catalogs (EarthScope / USGS)..."):
            try:
                count = poll_once(cfg, db, 30 * 24, alert_on_new=False, lakes=lakes)
                st.session_state["quake_sync_ok"] = f"Catalog check complete: {count} new event(s) stored. Lake screening records updated."
                st.session_state.pop("quake_sync_error", None)
            except Exception as exc:
                st.session_state["quake_sync_error"] = str(exc)
                st.session_state.pop("quake_sync_ok", None)
    if st.session_state.get("quake_sync_ok"):
        st.success(st.session_state["quake_sync_ok"])
    if st.session_state.get("quake_sync_error"):
        st.error("Catalog update failed: " + st.session_state["quake_sync_error"])
    st.caption("The first catalog source that responds is used; the supplied package falls back to USGS when earlier services fail.")
with right:
    st.markdown("<div class='panel'><b>MONITORING REGION</b><br><span style='color:#b9d1df'>Nepal and surrounding Himalayan region · supplied bounding box</span></div>", unsafe_allow_html=True)

period = st.selectbox("Earthquake history", [1, 7, 30, 90], index=2, format_func=lambda x: f"Last {x} days")
quakes = db.recent(days=period, min_mag=0.0, limit=500)
alerts = db.recent_lake_alerts(days=period)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Earthquakes stored", len(quakes))
m2.metric("Glacial lakes in inventory", len(lakes))
m3.metric("Lake screening records", len(alerts))
m4.metric("Catalog window", f"{period} days")

st.markdown("## 🗺️ Interactive Earthquake & Glacial Lake Map")
st.caption("The interactive map, map layers, earthquake history, lake markers, popups and what-if tool are served by the original nepal_quake web-map module. Its calculation/data modules are retained unchanged.")
components.iframe(map_url, height=850, scrolling=True)

with st.expander("Recent earthquake events (table view)"):
    if quakes:
        qdf = pd.DataFrame([{"Time (UTC)":q.get("time_utc"),"Magnitude":q.get("mag"),"Place":q.get("place"),"Depth (km)":q.get("depth_km"),"Latitude":q.get("lat"),"Longitude":q.get("lon"),"Catalog":q.get("source")} for q in quakes])
        st.dataframe(qdf, use_container_width=True, hide_index=True)
    else:
        st.info("No earthquake events are stored yet. Click 'Fetch recent earthquakes' to query the catalogs.")

with st.expander("Glacial lake screening records"):
    if alerts:
        lake_by_id = {lake.lake_id: lake for lake in lakes}
        rows=[]
        for a in alerts:
            lake=lake_by_id.get(a.get("lake_id"))
            if lake:
                rows.append({"Lake":lake.name,"Source rank":lake.rank,"Country":lake.country,"Screening level":a.get("level"),"Earthquake":a.get("place"),"Magnitude":a.get("mag"),"Distance (km)":round(a["dist_km"],1) if a.get("dist_km") is not None else None,"Estimated PGA (+1σ), g":round(a["pga_hi_g"],3) if a.get("pga_hi_g") is not None else None,"Event time (UTC)":a.get("time_utc")})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No stored lake screening records for this period. This is not evidence that all lakes are safe.")

with st.expander("Methodology, assumptions & limitations"):
    st.markdown("""
**What the screening does**
- Uses the supplied ICIMOD/UNDP 2020 inventory of 47 potentially dangerous glacial lakes.
- Estimates earthquake shaking at lake locations using the supplied Atkinson & Boore (2003) subduction-interface equation implementation.
- Compares the estimate with the reference level and configurable screening categories in the supplied `nepal_quake` package.

**What it does not do**
- It does not calculate a probability of lake outburst or predict a GLOF.
- It does not model moraine amplification, slope failure, landslides, ice avalanches or flood-wave routing.
- The reference level is based on a laboratory experiment, not a field-validated universal failure threshold.
- The supplied documentation notes that the ground-motion equation is not Nepal-specific and has important distance/site limitations.

See the combined project README and `nepal_quake/README.md` for full source references and technical limitations.
""")

st.caption("Nepal FloodGuard · Earthquake & GLOF Intelligence. Live catalog access requires internet connectivity. The bundled Nepal basemap and lake inventory are available locally.")
