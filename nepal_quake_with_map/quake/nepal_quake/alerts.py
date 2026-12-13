"""Simple alerts: a console banner + terminal bell, plus a desktop popup when possible."""
import shutil
import subprocess
import sys
from datetime import timedelta

from .db import parse_time

NPT = timedelta(hours=5, minutes=45)


def npt_str(time_utc: str) -> str:
    return (parse_time(time_utc) + NPT).strftime("%Y-%m-%d %H:%M:%S NPT")


def format_alert(q) -> str:
    mag = "?" if q.mag is None else f"{q.mag:.1f}"
    depth = "?" if q.depth_km is None else f"{q.depth_km:.0f} km"
    return (f"EARTHQUAKE  M{mag} {q.mag_type}  |  {q.place}  |  depth {depth}  |  "
            f"{npt_str(q.time_utc)}  |  ({q.lat:.2f}, {q.lon:.2f})")


def _desktop_notify(title: str, msg: str):
    try:
        if sys.platform.startswith("linux") and shutil.which("notify-send"):
            subprocess.run(["notify-send", "-u", "critical", title, msg], timeout=5)
        elif sys.platform == "darwin" and shutil.which("osascript"):
            safe = msg.replace('"', "'")
            subprocess.run(["osascript", "-e",
                            f'display notification "{safe}" with title "{title}"'], timeout=5)
        elif sys.platform == "win32":
            ps = ("[reflection.assembly]::loadwithpartialname('System.Windows.Forms')|Out-Null;"
                  f"[System.Windows.Forms.MessageBox]::Show('{msg.replace(chr(39), '')}','{title}')")
            subprocess.Popen(["powershell", "-Command", ps])
    except Exception:
        pass  # alerts must never crash the monitor


def lake_facts(lk) -> str:
    bits = []
    if lk.elevation_m is not None: bits.append(f"{lk.elevation_m:.0f} m a.s.l.")
    if lk.area_km2 is not None: bits.append(f"{lk.area_km2:.2f} km2")
    if lk.volume_mm3 is not None:
        bits.append(f"{lk.volume_mm3:.1f} million m3 (surveyed {lk.volume_year})")
    if lk.water_lowered: bits.append("water level lowered: " + lk.water_lowered.replace("Yes: ", ""))
    if lk.features: bits.append("report notes: " + lk.features)
    return "; ".join(bits)


def format_lake_alert(q, a) -> str:
    lk = a.lake
    return (f"LAKE ALERT [{a.level_name}]  Rank {lk.rank} lake: {lk.name} ({lk.country}, {lk.basin} basin)\n"
            f"  Quake M{q.mag:.1f} '{q.place}' at {npt_str(q.time_utc)}\n"
            f"  Distance {a.dist_epi_km:.0f} km | estimated PGA at lake {a.pga_median_g:.3f} g "
            f"(+1 sigma {a.pga_hi_g:.3f} g) = {a.fraction*100:.0f}% of the 0.25 g laboratory-experiment threshold\n"
            + (f"  Lake facts: {lake_facts(lk)}\n" if lake_facts(lk) else "") +
            f"  SCREENING LEVEL ONLY, not a probability of outburst. " + " ".join(a.notes))


def lake_alert(q, a):
    msg = format_lake_alert(q, a)
    bar = "#" * 100
    print(f"\a\a\n{bar}\n{msg}\n{bar}\n", flush=True)
    _desktop_notify(f"LAKE ALERT: Rank {a.lake.rank} {a.lake.name}",
                    f"M{q.mag:.1f} {q.place}; shaking {a.fraction*100:.0f}% of 0.25 g level ({a.level_name})")


def alert(q):
    line = format_alert(q)
    bar = "=" * min(len(line), 100)
    print(f"\a\n{bar}\n{line}\n{bar}\n", flush=True)
    _desktop_notify(f"Earthquake M{q.mag:.1f}" if q.mag is not None else "Earthquake", q.place)
