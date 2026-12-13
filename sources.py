"""Fetch earthquakes from FDSN event services (the data behind EarthScope's seismic tools)."""
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

from .db import Quake


def parse_fdsn_text(body: str, source: str) -> list[Quake]:
    """Parse FDSN `format=text`:
    EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|
    MagType|Magnitude|MagAuthor|EventLocationName[|EventType]
    """
    quakes = []
    for line in body.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("|")
        if len(f) < 13:
            continue

        def num(x):
            try:
                return float(x)
            except ValueError:
                return None

        lat, lon = num(f[2]), num(f[3])
        if lat is None or lon is None:
            continue
        t = f[1].strip()
        if not t.endswith("Z"):
            t += "Z"
        t = t.split(".")[0] + "Z" if "." in t else t   # drop fractional seconds
        quakes.append(Quake(
            event_id=f"{source}:{f[0].strip().split('/')[-1]}",
            source=source,
            time_utc=t,
            lat=lat, lon=lon,
            depth_km=num(f[4]),
            mag=num(f[10]),
            mag_type=f[9].strip(),
            place=f[12].strip() or "Unknown location",
        ))
    return quakes


def build_url(base: str, bbox: dict, start: datetime, min_mag: float) -> str:
    params = {
        "format": "text",
        "orderby": "time",
        "starttime": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "minlatitude": bbox["minlat"], "maxlatitude": bbox["maxlat"],
        "minlongitude": bbox["minlon"], "maxlongitude": bbox["maxlon"],
    }
    if min_mag > 0:
        params["minmagnitude"] = min_mag
    return base + "?" + urllib.parse.urlencode(params)


def fetch_recent(cfg, since_hours: float) -> tuple[list[Quake], str]:
    """Try each source in order; return (quakes, source_name). Raises if all fail."""
    start = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    errors = []
    for name, base in cfg.sources:
        url = build_url(base, cfg.bbox, start, cfg.min_magnitude)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "nepal-quake-monitor/1.0"})
            with urllib.request.urlopen(req, timeout=cfg.http_timeout) as r:
                if r.status == 204:          # FDSN: "no events"
                    return [], name
                body = r.read().decode("utf-8", "replace")
            return parse_fdsn_text(body, name), name
        except urllib.error.HTTPError as e:
            if e.code == 204:
                return [], name
            errors.append(f"{name}: HTTP {e.code}")
        except Exception as e:  # network, DNS, timeout
            errors.append(f"{name}: {e}")
    raise RuntimeError("all sources failed: " + "; ".join(errors))
