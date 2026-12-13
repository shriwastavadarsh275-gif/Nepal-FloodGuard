"""Offline demo: replays three 2015 Nepal earthquakes through the screening. No network needed
(map background tiles are the only thing that use the internet). Run: python -m nepal_quake demo

Event parameters are the hand-entered values from examples/backtest_2015.py (check against USGS before
citing); the aftershock origin time is approximate. All rows are marked source='demo'."""
from .assess import AssessConfig, assess_quake
from .db import Quake, QuakeDB
from .explain import explain_quake
from .lakes import load_lakes

DEMO_EVENTS = [
    Quake("demo:gorkha", "demo", "2015-04-25T06:11:26Z", 28.231, 84.731, 8.2, 7.8, "Mw", "Gorkha 2015 (demo replay)"),
    Quake("demo:aftershock", "demo", "2015-04-26T07:09:00Z", 27.77, 85.97, 22.0, 6.7, "Mw", "Aftershock 2015 (demo replay)"),
    Quake("demo:dolakha", "demo", "2015-05-12T07:05:19Z", 27.809, 86.066, 15.0, 7.3, "Mw", "Dolakha 2015 (demo replay)"),
]


def build_demo_db(db_path=":memory:", acfg: AssessConfig | None = None, say=None) -> QuakeDB:
    """A database holding the replayed 2015 events and their lake assessments.
    say: optional callable(str); if given, every step is narrated through it."""
    acfg = acfg or AssessConfig()
    lakes = load_lakes()
    if say:
        ranks = {r: sum(1 for l in lakes if l.rank == r) for r in ("I", "II", "III")}
        say(f"[1/4] Loaded {len(lakes)} potentially dangerous glacial lakes from the ICIMOD/UNDP (2020) CSV "
            f"(Rank I: {ranks['I']}, II: {ranks['II']}, III: {ranks['III']}).")
        say(f"[2/4] Created an empty in-memory database (nothing is written to disk).")
        say(f"[3/4] Replaying {len(DEMO_EVENTS)} real 2015 earthquakes through the screening:")
    db = QuakeDB(db_path)
    for i, q in enumerate(DEMO_EVENTS, 1):
        if say:
            say(f"\n  --- Event {i}/{len(DEMO_EVENTS)}: {q.place}, {q.time_utc} ---")
            res = explain_quake(q, lakes, acfg, say=say)
        else:
            res = assess_quake(q, lakes, acfg)
        db.upsert(q)
        for a in res:
            db.record_lake_alert(q.event_id, a.lake.lake_id, a.level, a.pga_median_g,
                                 a.pga_hi_g, a.fraction, a.dist_epi_km)
        if say:
            say(f"  STORED  1 quake and {len(res)} lake alert(s) in the database.")
    return db


def run_demo(port=8000, open_browser=True, quiet=False, host="127.0.0.1", domain=None):
    """Narrated offline demo (used by `python -m nepal_quake demo`). Blocks until Ctrl+C."""
    import threading, webbrowser
    from .config import Config
    from .site import describe, site_url
    from .webmap import serve
    say = None if quiet else (lambda m="": print(m, flush=True))
    if say:
        say("=" * 78)
        say("nepal_quake OFFLINE DEMO: no internet or live data is used. Every step is printed here.")
        say("=" * 78)
    db = build_demo_db(say=say)
    cfg = Config(db_path=":memory:", host=host, port=port, domain=domain, demo=True, trace=say)
    srv = serve(db, cfg)
    url = site_url(cfg.host, cfg.port, cfg.domain)
    if say:
        say("\n[4/4] Started the web server:")
        describe(cfg.host, cfg.port, cfg.domain, say=say)
        say("      The browser reads this database through /api/quakes and /api/lakes.")
        say("      Use the What-if panel or click the map: each request is explained below.\n")
    else:
        print(f"[demo] {url}   (Ctrl+C to stop)")
        if domain:
            describe(cfg.host, cfg.port, cfg.domain)
    if open_browser:
        webbrowser.open(url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
        print("\nstopped.")
