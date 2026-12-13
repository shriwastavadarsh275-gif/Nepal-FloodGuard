"""CLI:  python -m nepal_quake [run|once|serve|list]"""
import argparse
import threading
import webbrowser

from .config import Config
from .db import QuakeDB
from .monitor import poll_once, run_forever
from .webmap import serve
from .alerts import npt_str


def main():
    p = argparse.ArgumentParser(prog="nepal_quake", description=__doc__)
    p.add_argument("command", nargs="?", default="run",
                   choices=["run", "once", "serve", "list", "simulate"],
                   help="run = monitor + map (default); once = single fetch; "
                        "serve = map only; list = print stored events; "
                        "simulate = what-if quake, use --lat --lon --mag [--depth]")
    p.add_argument("--db", default="nepal_quakes.db")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--poll", type=int, default=60, help="seconds between checks")
    p.add_argument("--alert-mag", type=float, default=2.5, help="minimum magnitude to alert on")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--lat", type=float)
    p.add_argument("--lon", type=float)
    p.add_argument("--mag", type=float)
    p.add_argument("--depth", type=float, default=None, help="km (default: assume 10)")
    a = p.parse_args()

    if a.command == "simulate":
        from .db import Quake
        from .assess import assess_quake
        from .alerts import format_lake_alert
        from .lakes import load_lakes
        if None in (a.lat, a.lon, a.mag):
            p.error("simulate needs --lat --lon --mag")
        q = Quake("sim", "simulation", "2000-01-01T00:00:00Z", a.lat, a.lon, a.depth, a.mag, "Mw", "Scenario")
        res = assess_quake(q, load_lakes())
        print(f"Scenario M{a.mag} at ({a.lat}, {a.lon}): {len(res)} lake(s) at or above alert level\n")
        for r in res:
            print(format_lake_alert(q, r).replace("Quake M", "Scenario M"), "\n")
        return

    cfg = Config(db_path=a.db, port=a.port, poll_seconds=a.poll, alert_min_magnitude=a.alert_mag)
    db = QuakeDB(cfg.db_path)

    if a.command == "list":
        for q in db.recent(days=30):
            m = "?" if q["mag"] is None else f'{q["mag"]:.1f}'
            print(f'{npt_str(q["time_utc"])}  M{m:>4}  {q["place"]}')
        return
    if a.command == "once":
        n = poll_once(cfg, db, cfg.backfill_days * 24, alert_on_new=False)
        print(f"{n} new event(s) stored in {cfg.db_path}")
        return

    serve(db, cfg, background=(a.command == "run"))  # blocks for "serve"
    if a.command == "run":
        url = f"http://{cfg.host}:{cfg.port}/"
        print(f"[map] {url}   (Ctrl+C to stop)")
        if not a.no_browser:
            webbrowser.open(url)
        stop = threading.Event()
        try:
            run_forever(cfg, db, stop)
        except KeyboardInterrupt:
            stop.set()
            print("\nstopped.")


if __name__ == "__main__":
    main()
