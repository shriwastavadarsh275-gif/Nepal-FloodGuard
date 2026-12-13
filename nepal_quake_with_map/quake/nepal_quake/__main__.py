"""CLI:  python -m nepal_quake [run|once|serve|list]"""
import argparse
import threading
import webbrowser

from .config import Config
from .db import QuakeDB
from .monitor import poll_once, run_forever
from .webmap import serve
from .alerts import npt_str
from .site import DEFAULT_DOMAIN, describe, site_url


def main():
    try:
        _main()
    except PermissionError:
        raise SystemExit('permission denied: ports below 1024 (like 80) need admin rights. Use sudo/admin, or --port 8000.')
    except OSError as e:
        if e.errno in (98, 48, 10048):
            raise SystemExit('that port is already in use: stop the other program or pick another with --port.')
        raise


def _main():
    p = argparse.ArgumentParser(prog="nepal_quake", description=__doc__)
    p.add_argument("command", nargs="?", default="run",
                   choices=["run", "once", "serve", "list", "simulate", "demo"],
                   help="run = monitor + map (default); once = single fetch; "
                        "serve = map only; list = print stored events; "
                        "simulate = what-if quake, use --lat --lon --mag [--depth]; "
                        "demo = offline site with replayed 2015 events (no internet needed)")
    p.add_argument("--db", default="nepal_quakes.db")
    p.add_argument("--port", type=int, default=8000, help="use 80 for a clean address with no :port")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other devices on your wifi open the site")
    p.add_argument("--domain", nargs="?", const=DEFAULT_DOMAIN, default=None, metavar="NAME",
                   help=f"friendly local address, e.g. --domain nepalquake.test (bare --domain = {DEFAULT_DOMAIN})")
    p.add_argument("--poll", type=int, default=60, help="seconds between checks")
    p.add_argument("--alert-mag", type=float, default=2.5, help="minimum magnitude to alert on")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--quiet", action="store_true", help="demo: do not narrate the steps")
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

    if a.command == "demo":
        from .demo_mode import run_demo
        return run_demo(port=a.port, open_browser=not a.no_browser, quiet=a.quiet, host=a.host, domain=a.domain)

    cfg = Config(db_path=a.db, host=a.host, domain=a.domain, port=a.port, poll_seconds=a.poll, alert_min_magnitude=a.alert_mag)
    db = QuakeDB(cfg.db_path)

    if a.command == "list":
        for q in db.recent(days=30):
            m = "?" if q["mag"] is None else f'{q["mag"]:.1f}'
            print(f'{npt_str(q["time_utc"])}  M{m:>4}  {q["place"]}')
        return
    if a.command == "once":
        try:
            n = poll_once(cfg, db, cfg.backfill_days * 24, alert_on_new=False)
        except RuntimeError as e:          # every catalog unreachable
            raise SystemExit(f"could not fetch earthquakes: {e}")
        print(f"{n} new event(s) stored in {cfg.db_path}")
        return

    serve(db, cfg, background=(a.command == "run"))  # blocks for "serve"
    if a.command == "run":
        url = site_url(cfg.host, cfg.port, cfg.domain)
        describe(cfg.host, cfg.port, cfg.domain, say=lambda m: print("[site]" + m[1:] if m.startswith(" ") else m))
        print("[map] Ctrl+C to stop")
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
