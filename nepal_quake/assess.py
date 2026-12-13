"""Screening assessment: how strong is the estimated shaking at each lake, given a quake?

THIS IS NOT A PROBABILITY OF OUTBURST. No source provides one. It compares estimated shaking
(PGA) with the single literature threshold we use, and orders lakes by the ICIMOD hazard rank.

Sourced:
  * 0.25 g PGA = laboratory-experiment threshold used as the reference level (NOT a field-validated failure level;
    the 2026 HMA moraine study put idealised-slope failure at 0.5 g, so 0.25 g is deliberately more cautious).
  * Shaking estimate: Atkinson & Boore (2003), see gmpe.py.
  * Ranks: ICIMOD/UNDP 2020 report (Rank I highest hazard).
Design choices of this program (NOT from a source; edit in AssessConfig):
  * alert floors per rank, as a fraction of the reference threshold, and the level cut-offs;
  * +1 sigma shaking is used so alerts lean cautious;
  * depth assumed 10 km if the catalog gives none;
  * M >= 7: rupture length is not modelled (could not verify a scaling relation), so every lake
    within 200 km gets a REVIEW alert at minimum. 200 km is the range Hough et al. (2016) validated.
"""
import math
from dataclasses import dataclass, field

from .gmpe import pga_median_g, pga_plus_1sigma_g, M_MIN_CALIBRATED

LEVELS = {0: "NONE", 1: "NOTICE", 2: "REVIEW", 3: "APPROACHING", 4: "AT THRESHOLD"}


@dataclass
class AssessConfig:
    failure_pga_g: float = 0.25
    floor_fraction: dict = field(default_factory=lambda: {"I": 0.10, "II": 0.20, "III": 0.30})
    approaching_fraction: float = 0.5
    default_depth_km: float = 10.0
    large_mag: float = 7.0
    large_mag_radius_km: float = 200.0


@dataclass
class LakeAssessment:
    lake: object
    level: int
    dist_epi_km: float
    dist_hypo_km: float
    pga_median_g: float
    pga_hi_g: float
    fraction: float          # pga_hi / failure threshold
    notes: list
    rule: str = ""          # which rule set the level (for explanations; not part of as_dict)

    @property
    def level_name(self):
        return LEVELS[self.level]

    def as_dict(self) -> dict:
        """JSON-serialisable form (lake attributes nested under 'lake')."""
        return {"lake": self.lake.as_dict(), "level": self.level, "level_name": self.level_name,
                "dist_epi_km": self.dist_epi_km, "dist_hypo_km": self.dist_hypo_km,
                "pga_median_g": self.pga_median_g, "pga_plus_1sigma_g": self.pga_hi_g,
                "fraction_of_failure_pga": self.fraction, "notes": list(self.notes)}


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def assess_quake(q, lakes, cfg: AssessConfig = AssessConfig()):
    """Return LakeAssessments with level>0, most urgent first (level, then rank I before II before III)."""
    if q.mag is None:
        return []
    depth = q.depth_km if q.depth_km is not None else cfg.default_depth_km
    out = []
    for lake in lakes:
        d_epi = haversine_km(q.lat, q.lon, lake.lat, lake.lon)
        d_hypo = math.hypot(d_epi, depth)
        med = pga_median_g(q.mag, depth, d_hypo)
        hi = pga_plus_1sigma_g(med)
        frac = hi / cfg.failure_pga_g
        level, rule = 0, ""
        if frac >= 1.0:
            level, rule = 4, "shaking >= 100% of reference"
        elif frac >= cfg.approaching_fraction:
            level, rule = 3, f"shaking >= {cfg.approaching_fraction:.0%} of reference"
        elif frac >= cfg.floor_fraction[lake.rank]:
            level, rule = 1, f"reached the Rank {lake.rank} floor of {cfg.floor_fraction[lake.rank]:.0%}"
        if q.mag >= cfg.large_mag and d_epi <= cfg.large_mag_radius_km and level < 2:
            level, rule = 2, f"M>={cfg.large_mag:g} within {cfg.large_mag_radius_km:.0f} km"
        if level == 0:
            continue
        notes = ["Estimate is median rock-site shaking from a published equation, not a measurement."]
        if q.depth_km is None:
            notes.append(f"Depth not in catalog; assumed {cfg.default_depth_km:.0f} km.")
        if q.mag < M_MIN_CALIBRATED:
            notes.append("Magnitude below the equation's calibrated range (M5-8.3).")
        if d_hypo < 30:
            notes.append("Very close to the source: the equation (fitted to subduction-zone records) is least certain here.")
        if q.mag >= cfg.large_mag:
            notes.append("Large quake: rupture extent not modelled; shaking near the rupture may be higher.")
        out.append(LakeAssessment(lake, level, d_epi, d_hypo, med, hi, frac, notes, rule))
    rank_order = {"I": 0, "II": 1, "III": 2}
    out.sort(key=lambda a: (-a.level, rank_order[a.lake.rank], a.dist_epi_km))
    return out
