"""Polling loop: fetch -> store -> quake alert -> glacial-lake screening alert."""
import time
from datetime import datetime, timedelta, timezone

from . import alerts
from .assess import assess_quake, AssessConfig
from .db import QuakeDB, parse_time
from .lakes import load_lakes
from .sources import fetch_recent

_LAKES = None


def get_lakes():
    global _LAKES
    if _LAKES is None:
        _LAKES = load_lakes()
    return _LAKES


def poll_once(cfg, db: QuakeDB, hours: float, alert_on_new: bool = True,
              on_new=alerts.alert, on_lake=alerts.lake_alert, lakes=None,
              acfg: AssessConfig | None = None) -> int:
    lakes = lakes if lakes is not None else get_lakes()
    acfg = acfg or AssessConfig()
    quakes, src = fetch_recent(cfg, hours)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=cfg.alert_max_age_hours)
    new = 0
    for q in sorted(quakes, key=lambda x: x.time_utc):
        status = db.upsert(q)
        if status == "duplicate":
            continue
        fresh = parse_time(q.time_utc) >= cutoff
        if status == "new":
            new += 1
            if alert_on_new and fresh and (q.mag or 0) >= cfg.alert_min_magnitude:
                on_new(q)
        # Lake screening runs for new quakes AND catalog revisions (a magnitude upgrade can raise a level).
        # Backfill records assessments silently so the map history is complete.
        for a in assess_quake(q, lakes, acfg):
            raised = db.record_lake_alert(q.event_id, a.lake.lake_id, a.level,
                                          a.pga_median_g, a.pga_hi_g, a.fraction, a.dist_epi_km)
            if raised and alert_on_new and fresh:
                on_lake(q, a)
    return new


def run_forever(cfg, db: QuakeDB, stop=None):
    # First run: backfill history silently (no alert flood).
    if db.is_empty():
        try:
            n = poll_once(cfg, db, cfg.backfill_days * 24, alert_on_new=False)
            print(f"[monitor] backfilled {n} events from the last {cfg.backfill_days} days", flush=True)
        except Exception as e:
            print(f"[monitor] backfill failed, will retry: {e}", flush=True)
    while not (stop and stop.is_set()):
        try:
            n = poll_once(cfg, db, cfg.lookback_hours)
            stamp = datetime.now().strftime("%H:%M:%S")
            print(f"[monitor {stamp}] checked, {n} new event(s)", flush=True)
        except Exception as e:
            print(f"[monitor] fetch error (will retry): {e}", flush=True)
        for _ in range(cfg.poll_seconds):
            if stop and stop.is_set():
                return
            time.sleep(1)
