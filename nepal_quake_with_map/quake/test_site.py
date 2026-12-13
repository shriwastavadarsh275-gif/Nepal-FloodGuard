"""Tests for the embeddable website: stdlib server, WSGI app, /api/assess validation."""
import io, json, urllib.error, urllib.request
import nepal_quake as nq

mon = nq.QuakeMonitor()                      # never started: no network needed
srv = mon.serve(port=8795)
def get(path):
    try:
        r = urllib.request.urlopen(srv.url.rstrip("/") + path, timeout=5); return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

assert get("/static/leaflet.js")[0] == 200 and get("/static/images/layers.png")[0] == 200
assert get("/static/../config.py")[0] == 404 and get("/static/%2e%2e/config.py")[0] == 404 and get("/static/nope.js")[0] == 404
st, body = get("/"); assert st == 200 and b"What-if quake" in body
st, body = get("/api/assess?lat=28.231&lon=84.731&mag=7.8&depth=8.2")
d = json.loads(body); assert st == 200 and len(d["assessments"]) == 29 and d["reference_pga_g"] == 0.25
assert d["assessments"][0]["lake"]["name"] == "Thulagi" and d["assessments"][0]["level_name"] == "APPROACHING"
assert d["assessments"] == nq.assess_dicts(28.231, 84.731, 7.8, 8.2)              # web == library
for bad in ("", "?lat=x&lon=1&mag=5", "?lat=91&lon=1&mag=5", "?lat=28&lon=84&mag=nan",
            "?lat=28&lon=84&mag=inf", "?lat=28&lon=84&mag=5&depth=-3", "?lat=28&lon=84"):
    assert get("/api/assess" + bad)[0] == 400, bad
assert get("/api/quakes?days=abc")[0] == 400 and get("/api/lakes?days=abc")[0] == 400
assert all(get(u)[0] == 200 for u in ("/api/quakes?days=nan", "/api/lakes?days=inf", "/api/quakes?days=1e9"))
assert get("/api/quakes?days=30")[0] == 200 and get("/nope")[0] == 404
srv.shutdown()

# WSGI app (what Flask/gunicorn/waitress would call)
app = mon.wsgi_app()
def call(path, qs="", method="GET"):
    out = {}
    body = b"".join(app({"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": qs},
                        lambda s, h: out.update(status=s, headers=dict(h))))
    return out["status"], out["headers"], body
s, h, b = call("/api/assess", "lat=28.15&lon=84.71&mag=7.8&depth=8")
assert s.startswith("200") and h["Content-Type"] == "application/json" and json.loads(b)["assessments"]
assert call("/", method="POST")[0].startswith("405") and call("/x")[0].startswith("404")
assert call("/", method="HEAD")[2] == b""
print("SITE TESTS PASSED")

# ---- offline demo ----
import subprocess, sys, time, socket
d = nq.demo(port=8798)
def dget(path): return urllib.request.urlopen(d.url.rstrip("/") + path, timeout=5).read()
page = dget("/").decode(); assert "DEMO MODE" in page and '<option value="36500" selected>' in page
q = json.loads(dget("/api/quakes?days=36500"))["quakes"]; assert {x["event_id"] for x in q} == {"demo:gorkha", "demo:aftershock", "demo:dolakha"}
la = json.loads(dget("/api/lakes?days=36500"))
assert len(la["alerts"]) > 40 and any(a["lake_name"] == "Thulagi" and a["level"] == 3 for a in la["alerts"])
d.shutdown()
# CLI: python -m nepal_quake demo starts offline and serves
pr = subprocess.Popen([sys.executable, "-m", "nepal_quake", "demo", "--port", "8799", "--no-browser"],
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    for _ in range(50):
        try: socket.create_connection(("127.0.0.1", 8799), 0.2).close(); break
        except OSError: time.sleep(0.1)
    assert b"DEMO MODE" in urllib.request.urlopen("http://127.0.0.1:8799/", timeout=5).read()
finally:
    pr.terminate(); pr.wait(5)

# ---- narration ----
lines = []
d = nq.demo(port=8803, say=lines.append)
text = "\n".join(lines)
for needle in ("[1/4] Loaded 47", "[2/4]", "[3/4]", "Event 1/3", "STEP 2", "STEP 4  Worked example, Thulagi",
               "29 of 47 lakes flagged", "STORED  1 quake and 29 lake alert(s)"):
    assert needle in text, needle
urllib.request.urlopen(d.url, timeout=5).read()
urllib.request.urlopen(d.url + "api/quakes?days=36500", timeout=5).read()
urllib.request.urlopen(d.url + "api/quakes?days=36500", timeout=5).read()
urllib.request.urlopen(d.url + "api/assess?lat=27.8&lon=86.7&mag=6.5&depth=10", timeout=5).read()
text = "\n".join(lines)
assert "A browser requested the page" in text and text.count("asked /api/quakes") == 1     # logged once
assert "What-if request from the browser: M6.5 at (27.800, 86.700)" in text and "sent the result back" in text
d.shutdown()
q2 = nq.demo(port=8804); urllib.request.urlopen(q2.url + "api/assess?lat=27.8&lon=86.7&mag=6.5", timeout=5).read(); q2.shutdown()

# ---- own website + local domain ----
from nepal_quake.site import site_url, describe, hosts_help, resolves_locally, DEFAULT_DOMAIN
assert site_url("127.0.0.1", 8000) == "http://127.0.0.1:8000/"
assert site_url("127.0.0.1", 80, "nepalquake.test") == "http://nepalquake.test/"
assert site_url("127.0.0.1", 8000, DEFAULT_DOMAIN) == "http://nepalquake.localhost:8000/"
assert resolves_locally("anything.localhost") and not resolves_locally("no-such-name.invalid")
out = []; describe("127.0.0.1", 8000, "no-such-name.invalid", say=out.append)
assert "hosts" in "\n".join(out) or "tee -a /etc/hosts" in "\n".join(out) or "Add-Content" in "\n".join(out)
assert "no-such-name.invalid" in hosts_help("no-such-name.invalid")
out = []; describe("127.0.0.1", 8000, DEFAULT_DOMAIN, say=out.append); assert len(out) == 1 and "nepalquake.localhost:8000" in out[0]
w = nq.demo(port=8809, domain="nepalquake.localhost"); assert w.url == "http://nepalquake.localhost:8809/"
raw = lambda p: urllib.request.urlopen(f"http://127.0.0.1:8809{p}", timeout=5)
assert b"not a probability" in raw("/about").read() and json.loads(raw("/health").read())["status"] == "ok"
assert raw("/favicon.ico").status == 204 and b"/about" in raw("/").read()
w.shutdown()
assert call("/health")[0].startswith("200") and call("/favicon.ico")[0].startswith("204") and b"About" in call("/about")[2]
r = subprocess.run([sys.executable, "-m", "nepal_quake", "demo", "--port", "-1", "--no-browser", "--quiet"],
                   capture_output=True, text=True, timeout=10)
assert r.returncode != 0
print("DOMAIN TESTS PASSED")

# ---- bundled offline basemap ----
import struct, re
dm = nq.demo(port=8816)
png = urllib.request.urlopen(dm.url + "static/nepal_offline.png", timeout=5)
data = png.read(); assert png.headers["Content-Type"] == "image/png" and data[:8] == b"\x89PNG\r\n\x1a\n"
w, h = struct.unpack(">II", data[16:24])
import math
merc = lambda la: math.log(math.tan(math.pi / 4 + math.radians(la) / 2))
assert abs(h / w - (merc(34) - merc(22)) / math.radians(92 - 76)) < 0.002, (w, h)     # Web Mercator aspect for 76-92E, 22-34N
page = urllib.request.urlopen(dm.url, timeout=5).read().decode()
assert "[[22,76],[34,92]]" in page and "const DEMO = true;" in page                    # demo opens on the offline map
dm.shutdown()
live = nq.QuakeMonitor().serve(port=8817)
assert "const DEMO = /*DEMO_FLAG*/false;" in urllib.request.urlopen(live.url, timeout=5).read().decode()   # live site keeps street tiles
live.shutdown()
print("BASEMAP TESTS PASSED")
print("DEMO TESTS PASSED")
