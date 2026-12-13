"""Settings for the Nepal earthquake monitor. Edit here or override via CLI flags."""
from dataclasses import dataclass, field
from pathlib import Path

# "In and around Nepal": Nepal plus a margin covering the Himalayan front,
# Tibet border region, northern India and Bhutan/Sikkim.
NEPAL_BBOX = {"minlat": 25.0, "maxlat": 31.5, "minlon": 79.0, "maxlon": 89.0}

# FDSN event web services, tried in order until one answers.
# All three speak the same API (format=text), so one parser handles them.
DEFAULT_SOURCES = [
    ("EarthScope", "https://service.earthscope.org/fdsnws/event/1/query"),
    ("EarthScope-legacy", "https://service.iris.edu/fdsnws/event/1/query"),
    ("USGS", "https://earthquake.usgs.gov/fdsnws/event/1/query"),
]


@dataclass
class Config:
    db_path: Path = Path("nepal_quakes.db")
    bbox: dict = field(default_factory=lambda: dict(NEPAL_BBOX))
    sources: list = field(default_factory=lambda: list(DEFAULT_SOURCES))
    poll_seconds: int = 60          # how often to check for new events
    min_magnitude: float = 0.0      # store everything the catalog gives us
    alert_min_magnitude: float = 2.5
    backfill_days: int = 30         # history pulled on first run
    lookback_hours: int = 48        # window re-queried each poll (catches revisions)
    alert_max_age_hours: int = 24   # never alert for events older than this
    http_timeout: int = 20
    host: str = "127.0.0.1"
    port: int = 8000
    domain: str | None = None       # friendly local name for display, e.g. nepalquake.test
    trace: object = None            # optional callable(str): narrates what the server is doing (demo)
    demo: bool = False              # offline demo site: replayed 2015 events, 'all time' view
