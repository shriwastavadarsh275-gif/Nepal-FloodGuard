"""Public API. Everything here is silent: no printing, bells, popups or threads unless you ask.

    import nepal_quake as nq

    # 1. One-off: what does a quake do to the 47 lakes?
    for a in nq.assess(lat=28.15, lon=84.71, mag=7.8, depth_km=8):
        print(a.level_name, a.lake.name, a.dist_epi_km, a.fraction)

    # 2. Live: call your own functions when quakes / lake alerts appear
    mon = nq.QuakeMonitor(on_quake=my_fn, on_lake=my_other_fn)
    mon.start()      # background thread; mon.stop() to end
"""
import threading
from datetime import datetime, timedelta, timezone

from .assess import AssessConfig, LakeAssessment, assess_quake, haversine_km
from .config import Config
from .db import Quake, QuakeDB, parse_time
from .gmpe import pga_median_g, pga_plus_1sigma_g
from .lakes import Lake, load_lakes
from .monitor import poll_once
from .sources import fetch_recent
from .site import describe, site_url
from .webmap import serve as _serve, wsgi_app as _wsgi_app

_LAKES = None


def lakes() -> list[Lake]:
    """The 47 ICIMOD/UNDP (2020) potentially dangerous glacial lakes (loaded once, cached)."""
    global _LAKES
    if _LAKES is None:
        _LAKES = load_lakes()
    return list(_LAKES)


def assess(lat: float, lon: float, mag: float, depth_km: float | None = None,
           config: AssessConfig | None = None, lake_list: list[Lake] | None = None) -> list[LakeAssessment]:
    """Screen one quake against the lakes. Returns only lakes at or above NOTICE, most urgent first.
    This is a screening level, NOT a probability of outburst."""
    q = Quake("adhoc", "api", "1970-01-01T00:00:00Z", lat, lon, depth_km, mag, "Mw", "")
    return assess_quake(q, lake_list if lake_list is not None else lakes(), config or AssessConfig())


def assess_dicts(*args, **kwargs) -> list[dict]:
    """Same as assess() but returns plain dicts (ready for json.dumps)."""
    return [a.as_dict() for a in assess(*args, **kwargs)]


def shaking_at_lake(lake: Lake, lat: float, lon: float, mag: float,
                    depth_km: float = 10.0) -> dict:
    """Estimated rock-site PGA at one lake (Atkinson & Boore 2003 interface), regardless of alert level."""
    d_epi = haversine_km(lat, lon, lake.lat, lake.lon)
    d_hypo = (d_epi ** 2 + depth_km ** 2) ** 0.5
    med = pga_median_g(mag, depth_km, d_hypo)
    return {"dist_epi_km": d_epi, "pga_median_g": med, "pga_plus_1sigma_g": pga_plus_1sigma_g(med)}


def nearest_lakes(lat: float, lon: float, n: int = 5) -> list[tuple[Lake, float]]:
    """(lake, distance_km) for the n lakes closest to a point."""
    out = sorted(((lk, haversine_km(lat, lon, lk.lat, lk.lon)) for lk in lakes()), key=lambda t: t[1])
    return out[:n]


class QuakeMonitor:
    """Polls FDSN catalogs in a background thread and calls YOUR callbacks.

    on_quake(quake: Quake)                      new quake >= alert_min_magnitude, not older than max age
    on_lake(quake: Quake, a: LakeAssessment)    new/raised lake alert
    on_error(exc: Exception)                    fetch failure (default: ignored, it retries)
    Callbacks run on the monitor thread; exceptions inside them are caught so the monitor keeps running.
    db_path=":memory:" (default) keeps nothing on disk; give a file path to persist history.
    """

    def __init__(self, on_quake=None, on_lake=None, on_error=None, *, db_path=":memory:",
                 poll_seconds: int = 60, alert_min_magnitude: float = 2.5, backfill_days: int = 30,
                 bbox: dict | None = None, sources: list | None = None,
                 assess_config: AssessConfig | None = None):
        kw = dict(db_path=db_path, poll_seconds=poll_seconds,
                  alert_min_magnitude=alert_min_magnitude, backfill_days=backfill_days)
        if bbox: kw["bbox"] = bbox
        if sources: kw["sources"] = sources
        self.cfg = Config(**kw)
        self.db = QuakeDB(self.cfg.db_path)
        self.assess_config = assess_config
        self._cb = (on_quake, on_lake, on_error)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _safe(self, fn):
        def run(*a):
            if fn is None:
                return
            try:
                fn(*a)
            except Exception as e:           # a buggy callback must not kill monitoring
                self._error(e)
        return run

    def _error(self, e):
        if self._cb[2]:
            try: self._cb[2](e)
            except Exception: pass

    def poll(self, hours: float | None = None, notify: bool = True) -> int:
        """One synchronous check. Returns number of new quakes. Raises if every source fails."""
        return poll_once(self.cfg, self.db, hours or self.cfg.lookback_hours, alert_on_new=notify,
                         on_new=self._safe(self._cb[0]), on_lake=self._safe(self._cb[1]),
                         acfg=self.assess_config)

    def _loop(self):
        if self.db.is_empty():
            try: self.poll(self.cfg.backfill_days * 24, notify=False)   # silent history load
            except Exception as e: self._error(e)
        while not self._stop.is_set():
            try: self.poll()
            except Exception as e: self._error(e)
            self._stop.wait(self.cfg.poll_seconds)

    def start(self) -> "QuakeMonitor":
        if self._thread and self._thread.is_alive():
            return self
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="nepal-quake", daemon=True)
        self._thread.start()
        return self

    def stop(self, timeout: float = 5.0):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)

    def recent_quakes(self, days: float = 30, min_mag: float = 0.0) -> list[dict]:
        return self.db.recent(days, min_mag)

    def recent_lake_alerts(self, days: float = 30) -> list[dict]:
        return self.db.recent_lake_alerts(days)

    def serve(self, host: str = "127.0.0.1", port: int = 8000, background: bool = True,
              domain: str | None = None):
        """Start the built-in website (live map + what-if + JSON API) on this monitor's data.
        Returns the server (srv.shutdown() to stop). background=False blocks."""
        self.cfg.host, self.cfg.port, self.cfg.domain = host, port, domain
        srv = _serve(self.db, self.cfg, background=background, acfg=self.assess_config)
        srv.url = site_url(host, port, domain)
        return srv

    def wsgi_app(self):
        """WSGI callable for the same website, to mount in Flask/Django/FastAPI or run with gunicorn."""
        return _wsgi_app(self.db, self.cfg, self.assess_config)

    def __enter__(self): return self.start()
    def __exit__(self, *exc): self.stop()


def demo(host: str = "127.0.0.1", port: int = 8000, say=None, domain: str | None = None):
    """Start the offline demo website (replayed 2015 events). Returns the server; srv.url, srv.shutdown().
    say: optional callable(str) that receives a step-by-step narration (e.g. say=print)."""
    from .demo_mode import build_demo_db
    cfg = Config(db_path=":memory:", host=host, port=port, domain=domain, demo=True, trace=say)
    srv = _serve(build_demo_db(say=say), cfg)
    srv.url = site_url(host, port, domain)
    return srv


def run(host: str = "127.0.0.1", port: int = 8000, db_path=":memory:", domain: str | None = None,
        **monitor_kwargs):
    """One call: start the live monitor and its website, and block until Ctrl+C.
        import nepal_quake as nq; nq.run(port=8000, db_path="quakes.db")"""
    mon = QuakeMonitor(db_path=db_path, **monitor_kwargs).start()
    srv = mon.serve(host, port, domain=domain)
    describe(host, port, domain, say=lambda m: print(m, flush=True))
    print("nepal_quake running (Ctrl+C to stop)", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        srv.shutdown()
        mon.stop()


__all__ = ["run", "demo", "lakes", "assess", "assess_dicts", "shaking_at_lake", "nearest_lakes", "QuakeMonitor",
           "AssessConfig", "LakeAssessment", "Lake", "Quake", "Config", "fetch_recent"]
