"""Minimal embedding examples. Run from the project root: python examples/embed.py"""
import json
import nepal_quake as nq

# --- 1. Pure function: no network, no threads, no printing ---
hits = nq.assess(lat=28.15, lon=84.71, mag=7.8, depth_km=8)
print(len(hits), "lakes flagged;", "top:", hits[0].lake.name, hits[0].level_name)
print(json.dumps(nq.assess_dicts(28.15, 84.71, 7.8, 8)[0], indent=2)[:400], "...")

# --- 2. Closest lakes to a point (e.g. a hydropower site) ---
for lake, km in nq.nearest_lakes(27.8, 86.7, n=3):
    print(f"{lake.name:15s} rank {lake.rank}  {km:5.1f} km  vol={lake.volume_mm3}")

# --- 3. Live monitor feeding your own code (needs internet) ---
if __name__ == "__main__":
    def on_quake(q):      print("quake", q.mag, q.place)
    def on_lake(q, a):    print("lake ", a.level_name, a.lake.name, f"{a.fraction:.0%}")
    with nq.QuakeMonitor(on_quake, on_lake, on_error=lambda e: print("err:", e)):
        import time; time.sleep(5)      # your program keeps running; callbacks fire on a thread
