"""SQLite storage. Only events inside the configured bounding box are ever inserted."""
import sqlite3
import threading
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone


@dataclass
class Quake:
    event_id: str
    source: str
    time_utc: str          # ISO 8601, e.g. 2026-12-13T05:10:22Z
    lat: float
    lon: float
    depth_km: float | None
    mag: float | None
    mag_type: str
    place: str

    def as_dict(self):
        return asdict(self)


SCHEMA = """
CREATE TABLE IF NOT EXISTS quakes (
    event_id   TEXT PRIMARY KEY,
    source     TEXT NOT NULL,
    time_utc   TEXT NOT NULL,
    lat        REAL NOT NULL,
    lon        REAL NOT NULL,
    depth_km   REAL,
    mag        REAL,
    mag_type   TEXT,
    place      TEXT,
    first_seen TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quakes_time ON quakes(time_utc);
CREATE TABLE IF NOT EXISTS lake_alerts (
    event_id  TEXT NOT NULL,
    lake_id   TEXT NOT NULL,
    level     INTEGER NOT NULL,
    pga_med_g REAL, pga_hi_g REAL, fraction REAL, dist_km REAL,
    created   TEXT NOT NULL,
    PRIMARY KEY (event_id, lake_id)
);
"""

_FMT = "%Y-%m-%dT%H:%M:%SZ"


def _clamp_days(days) -> float:
    """Finite, between 0 and 100 years; NaN/inf/garbage fall back to 30."""
    try:
        d = float(days)
    except (TypeError, ValueError):
        return 30.0
    return 30.0 if d != d else min(max(d, 0.0), 36500.0)


def parse_time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


class QuakeDB:
    def __init__(self, path):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(SCHEMA)

    def is_empty(self) -> bool:
        with self.lock:
            return self.conn.execute("SELECT 1 FROM quakes LIMIT 1").fetchone() is None

    def _is_duplicate(self, q: Quake) -> bool:
        """Same physical event reported by ANOTHER catalog: within 60 s and ~0.5 degree.
        Same-catalog events are never merged (separate shocks in an aftershock sequence)."""
        t = parse_time(q.time_utc)
        lo = (t - timedelta(seconds=60)).strftime(_FMT)
        hi = (t + timedelta(seconds=60)).strftime(_FMT)
        row = self.conn.execute(
            "SELECT 1 FROM quakes WHERE time_utc BETWEEN ? AND ? "
            "AND abs(lat-?) < 0.5 AND abs(lon-?) < 0.5 AND source != ? LIMIT 1",
            (lo, hi, q.lat, q.lon, q.source),
        ).fetchone()
        return row is not None

    def record_lake_alert(self, event_id, lake_id, level, pga_med, pga_hi, fraction, dist_km) -> bool:
        """Store the assessment. True if new, or if a revised quake raised the level."""
        with self.lock:
            row = self.conn.execute(
                "SELECT level FROM lake_alerts WHERE event_id=? AND lake_id=?", (event_id, lake_id)
            ).fetchone()
            now = datetime.now(timezone.utc).strftime(_FMT)
            if row is None:
                self.conn.execute("INSERT INTO lake_alerts VALUES (?,?,?,?,?,?,?,?)",
                                  (event_id, lake_id, level, pga_med, pga_hi, fraction, dist_km, now))
                self.conn.commit()
                return True
            raised = level > row["level"]
            self.conn.execute(
                "UPDATE lake_alerts SET level=?, pga_med_g=?, pga_hi_g=?, fraction=?, dist_km=? "
                "WHERE event_id=? AND lake_id=?",
                (level, pga_med, pga_hi, fraction, dist_km, event_id, lake_id))
            self.conn.commit()
            return raised

    def recent_lake_alerts(self, days: float = 30):
        days = _clamp_days(days)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(_FMT)
        with self.lock:
            rows = self.conn.execute(
                "SELECT a.*, q.time_utc, q.mag, q.mag_type, q.place, q.lat AS qlat, q.lon AS qlon, "
                "q.depth_km FROM lake_alerts a JOIN quakes q ON q.event_id = a.event_id "
                "WHERE q.time_utc >= ? ORDER BY q.time_utc DESC, a.level DESC", (since,)
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert(self, q: Quake) -> str:
        """Insert or refresh. Returns 'new', 'updated' (catalog revision) or 'duplicate'."""
        with self.lock:
            existing = self.conn.execute(
                "SELECT 1 FROM quakes WHERE event_id=?", (q.event_id,)
            ).fetchone()
            if existing:  # catalogs revise magnitude/location; keep latest
                self.conn.execute(
                    "UPDATE quakes SET time_utc=?, lat=?, lon=?, depth_km=?, mag=?, "
                    "mag_type=?, place=? WHERE event_id=?",
                    (q.time_utc, q.lat, q.lon, q.depth_km, q.mag, q.mag_type, q.place, q.event_id),
                )
                self.conn.commit()
                return "updated"
            if self._is_duplicate(q):
                return "duplicate"
            now = datetime.now(timezone.utc).strftime(_FMT)
            self.conn.execute(
                "INSERT INTO quakes VALUES (?,?,?,?,?,?,?,?,?,?)",
                (q.event_id, q.source, q.time_utc, q.lat, q.lon, q.depth_km,
                 q.mag, q.mag_type, q.place, now),
            )
            self.conn.commit()
            return "new"

    def recent(self, days: float = 30, min_mag: float = 0.0, limit: int = 5000):
        days = _clamp_days(days)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(_FMT)
        with self.lock:
            rows = self.conn.execute(
                "SELECT * FROM quakes WHERE time_utc >= ? AND COALESCE(mag,0) >= ? "
                "ORDER BY time_utc DESC LIMIT ?",
                (since, min_mag, limit),
            ).fetchall()
        return [dict(r) for r in rows]
