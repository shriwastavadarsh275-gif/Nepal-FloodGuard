"""Offline end-to-end test using a fake FDSN server."""
import json, os, tempfile, threading, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from nepal_quake.config import Config
from nepal_quake.db import QuakeDB
from nepal_quake.gmpe import pga_median_g
from nepal_quake.lakes import load_lakes
from nepal_quake.monitor import poll_once
from nepal_quake.webmap import serve


def iso(mins_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=mins_ago)).strftime("%Y-%m-%dT%H:%M:%S.123456")

HDR = "#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName|EventType\n"
state = {"rows": [
    f"111|{iso(600)}|28.2|84.7|10.0|a|c|c|id|mb|4.1|a|Nepal|earthquake",
    f"112|{iso(300)}|27.7|85.3|12.0|a|c|c|id|ml|2.0|a|Kathmandu, Nepal|earthquake",
]}

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = (HDR + "\n".join(state["rows"]) + "\n").encode()
        self.send_response(200); self.end_headers(); self.wfile.write(body)

srv = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()

cfg = Config(db_path=os.path.join(tempfile.mkdtemp(), "t.db"), port=8765,
             sources=[("Dead", "http://127.0.0.1:1/x"),            # must fall through
                      ("Fake", f"http://127.0.0.1:{srv.server_port}/q")])
db = QuakeDB(cfg.db_path)
alerts, lake_alerts = [], []
lk = lambda q, a: lake_alerts.append((q, a))
poll = lambda h, **kw: poll_once(cfg, db, h, on_new=alerts.append, on_lake=lk, **kw)

# --- GMPE sanity (hand-computed against Atkinson & Boore 2003 interface equation) ---
assert abs(pga_median_g(7.8, 15, 50) - 0.106) < 0.01, pga_median_g(7.8, 15, 50)
assert pga_median_g(6, 10, 20) > pga_median_g(6, 10, 80) > pga_median_g(5, 10, 80)

# --- lakes ---
lakes = load_lakes()
assert len(lakes) == 47 and sum(l.rank == "I" for l in lakes) == 31
assert sum(l.rank == "II" for l in lakes) == 12 and sum(l.rank == "III" for l in lakes) == 4

by_id = {l.lake_id: l for l in lakes}
assert by_id["GL086925E27898N"].volume_mm3 == 78.4 and by_id["GL084485E28488N"].elevation_m == 4014.8
assert sum(l.elevation_m is not None for l in lakes) == 5 and sum(l.volume_mm3 is not None for l in lakes) == 3
assert all(l.data_source for l in lakes if l.elevation_m is not None)   # every number carries its source
assert by_id["GL086476E27861N"].water_lowered.startswith("Yes")
# 1. backfill is silent for quake AND lake notifications
assert poll(720, alert_on_new=False) == 2 and not alerts and not lake_alerts
# 2. re-poll: nothing new
assert poll(48) == 0
# 3. new M5.2 in central Nepal: quake alert fires; lake screening is recorded
state["rows"].append(f"113|{iso(1)}|28.0|85.0|15.0|a|c|c|id|mww|5.2|a|Central Nepal|earthquake")
assert poll(48) == 1 and len(alerts) == 1
n_before = len(lake_alerts)
# 4. a strong shallow quake right next to Thulagi (Rank I, 28.488N 84.485E) -> lake alert, highest level
state["rows"].append(f"114|{iso(10)}|28.45|84.50|8.0|a|c|c|id|mww|6.8|a|Gorkha, Nepal|earthquake")
assert poll(48) == 1
new = lake_alerts[n_before:]
thul = [a for q, a in new if a.lake.name == "Thulagi"]
assert thul and thul[0].lake.rank == "I" and thul[0].level >= 1 and thul[0].fraction > 0.2, [(a.lake.name, a.level_name) for q, a in new]
# 5. alerts are not repeated on the next poll, but a catalog upgrade of magnitude can raise a level
k = len(lake_alerts)
assert poll(48) == 0 and len(lake_alerts) == k
state["rows"][3] = state["rows"][3].replace("|6.8|", "|7.4|")
poll(48)
assert len(lake_alerts) > k, "upgraded magnitude should raise at least one lake level"
# 6. a distant moderate quake (SE of study area) does not alert any lake
k = len(lake_alerts)
state["rows"].append(f"115|{iso(20)}|25.2|88.8|10.0|a|c|c|id|ml|4.5|a|India|earthquake")
poll(48); assert len(lake_alerts) == k
# 7. map server + lake API
serve(db, cfg)
d = json.load(urllib.request.urlopen("http://127.0.0.1:8765/api/lakes?days=30"))
assert len(d["lakes"]) == 47 and d["alerts"], d.keys()
assert any(a["lake_name"] == "Thulagi" for a in d["alerts"])
q = json.load(urllib.request.urlopen("http://127.0.0.1:8765/api/quakes?days=30&min_mag=4"))
assert len(q["quakes"]) == 4
html = urllib.request.urlopen("http://127.0.0.1:8765/").read().decode()
assert "Glacial-lake alerts" in html and "leaflet" in html
print("ALL TESTS PASSED;", len(db.recent(30)), "events,", len(d["alerts"]), "lake alerts stored")
