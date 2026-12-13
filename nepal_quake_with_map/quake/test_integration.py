"""Library-use tests (offline): pure functions, JSON-safe output, callbacks, no import side effects."""
import json, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

before = threading.active_count()
import nepal_quake as nq
assert threading.active_count() == before, "import must not start threads"

# pure functions
hits = nq.assess(28.45, 84.50, 6.8, 8)
assert hits and hits[0].lake.name == "Thulagi"
json.dumps(nq.assess_dicts(28.45, 84.50, 6.8, 8))                     # serialisable
assert nq.assess(25.2, 88.8, 4.5) == []                               # distant small quake: nothing
assert len(nq.lakes()) == 47 and nq.nearest_lakes(27.9, 86.9, 1)[0][0].name == "Imja Tsho"
s = nq.shaking_at_lake(nq.lakes()[0], 28.0, 85.0, 6.0)
assert 0 < s["pga_median_g"] < s["pga_plus_1sigma_g"]

# monitor with callbacks against a fake FDSN server
def iso(m): return (datetime.now(timezone.utc) - timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%S.1")
HDR = "#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName|EventType\n"
rows = [f"1|{iso(600)}|28.2|84.7|10|a|c|c|i|mb|4.1|a|Old|earthquake"]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = (HDR + "\n".join(rows) + "\n").encode(); self.send_response(200); self.end_headers(); self.wfile.write(b)
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

quakes, lake_hits, errors = [], [], []
def bad_cb(q): raise RuntimeError("user bug")
mon = nq.QuakeMonitor(on_quake=lambda q: (quakes.append(q), bad_cb(q)),
                      on_lake=lambda q, a: lake_hits.append((q, a)), on_error=errors.append,
                      poll_seconds=1, sources=[("Dead", "http://127.0.0.1:1/x"),
                      ("Fake", f"http://127.0.0.1:{srv.server_port}/q")])
mon.start()
time.sleep(1.5)
assert not quakes, "backfill must be silent"
rows.append(f"2|{iso(1)}|28.45|84.50|8|a|c|c|i|mww|6.8|a|Gorkha|earthquake")
time.sleep(2.5)
mon.stop()
assert len(quakes) == 1 and quakes[0].mag == 6.8
assert any(a.lake.name == "Thulagi" for q, a in lake_hits)
assert any("user bug" in str(e) for e in errors), "callback exceptions go to on_error, monitor survives"
assert mon.recent_lake_alerts() and len(mon.recent_quakes()) == 2
print("INTEGRATION TESTS PASSED")

# ---- regression tests for bugs found during testing ----
import urllib.request
from nepal_quake.db import Quake, QuakeDB
from nepal_quake.alerts import npt_str
from nepal_quake.webmap import PAGE, serve
from nepal_quake.config import Config
db = QuakeDB(":memory:")
a = Quake("U:1", "U", "2015-04-25T06:11:26Z", 28.23, 84.73, 8, 7.8, "Mww", "main")
b = Quake("U:2", "U", "2015-04-25T06:12:30Z", 28.40, 84.80, 10, 5.9, "mb", "aftershock")
c = Quake("E:9", "E", "2015-04-25T06:11:27Z", 28.24, 84.74, 9, 7.8, "Mw", "main (other catalog)")
assert [db.upsert(a), db.upsert(b), db.upsert(c)] == ["new", "new", "duplicate"]   # same-catalog aftershock kept
assert db.recent(float("nan")) is not None and db.recent(1e12) is not None
assert "const esc" in PAGE and "${q.place}" not in PAGE
assert npt_str("2015-04-25T06:11:26Z").startswith("2015-04-25 11:56:26")             # Gorkha local time
cfg = Config(db_path=":memory:", port=8793); serve(db, cfg)
for u in ("/api/quakes?days=nan", "/api/lakes?days=inf", "/api/quakes?days=1e9"):
    assert urllib.request.urlopen("http://127.0.0.1:8793" + u, timeout=5).status == 200

# ---- 2015 backtest bounds ----
g = nq.assess(28.231, 84.731, 7.8, 8.2)
assert len(g) == 29 and {x.level_name for x in g} == {"REVIEW", "NOTICE", "APPROACHING"}   # 0.25 g threshold
th = next(x for x in g if x.lake.name == "Thulagi")
assert 0.60 < th.fraction < 0.80 and th.level_name == "APPROACHING", th.fraction
assert not any(x.level >= 4 for x in nq.assess(27.809, 86.066, 7.3, 15))            # Dolakha never reaches AT THRESHOLD
# AT THRESHOLD only reachable by extreme near-source M8+ scenarios at 0.25 g; no 2015 event reaches it
from nepal_quake.gmpe import pga_median_g, pga_plus_1sigma_g
mx = max(pga_plus_1sigma_g(pga_median_g(M / 10, h, max(h, r))) / 0.25
         for M in range(50, 86) for h in (2, 5, 8, 10, 15, 20, 30) for r in (0, 2, 5, 10, 20))
assert 1.0 < mx < 1.3, mx
print("REGRESSION + BACKTEST TESTS PASSED")
