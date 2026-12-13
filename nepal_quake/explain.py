"""Step-by-step narration of one screening, for demos and teaching. Pure printing; changes no results.

    from nepal_quake.explain import explain_quake
    explain_quake(quake, lakes, AssessConfig())            # prints to the terminal
    explain_quake(quake, lakes, AssessConfig(), say=log)   # or send each line to your own function
"""
import math

from .assess import AssessConfig, assess_quake, haversine_km
from .gmpe import (C1, C2, C3, C4, SIGMA_LOG10, M_MIN_CALIBRATED,
                   pga_median_g, pga_plus_1sigma_g)


def explain_quake(q, lakes, acfg: AssessConfig | None = None, say=print, max_rows: int = 12):
    acfg = acfg or AssessConfig()
    depth = q.depth_km if q.depth_km is not None else acfg.default_depth_km
    ref = acfg.failure_pga_g
    say(f"  STEP 1  Input quake: M{q.mag:g} at ({q.lat:.3f}, {q.lon:.3f}), depth {depth:g} km"
        + ("" if q.depth_km is not None else f"  (catalog gave none, assumed {depth:g} km)"))
    say(f"  STEP 2  Shaking model: Atkinson & Boore (2003) subduction-interface equation, rock site")
    say(f"          log10(PGA cm/s2) = {C1} + {C2}*M + {C3}*depth + ({C4})*R - g*log10(R);  one sigma = {SIGMA_LOG10} (log10 units)")
    say(f"          reference level = {ref:g} g; alert floors by rank = "
        + ", ".join(f"{k}:{v:.0%}" for k, v in acfg.floor_fraction.items())
        + f"; APPROACHING at {acfg.approaching_fraction:.0%}; AT THRESHOLD at 100%")
    if q.mag < M_MIN_CALIBRATED:
        say(f"          note: M{q.mag:g} is below the equation's calibrated range (M{M_MIN_CALIBRATED:g}-8.3)")
    say(f"  STEP 3  For each of the {len(lakes)} lakes: distance -> median PGA -> +1 sigma -> % of reference -> alert level")
    res = assess_quake(q, lakes, acfg)
    flagged = {a.lake.lake_id for a in res}
    if res:
        say(f"          {'lake':26s} rk {'epi km':>6s} {'hypo km':>7s} {'median g':>8s} {'+1sig g':>7s} {'% ref':>5s}  level / rule")
        for a in res[:max_rows]:
            say(f"          {a.lake.name[:26]:26s} {a.lake.rank:>3s} {a.dist_epi_km:6.0f} {a.dist_hypo_km:7.0f} "
                f"{a.pga_median_g:8.3f} {a.pga_hi_g:7.3f} {a.fraction:5.0%}  {a.level_name} ({a.rule})")
        if len(res) > max_rows:
            say(f"          ... and {len(res) - max_rows} more flagged lake(s) (all shown on the map)")
    others = [lk for lk in lakes if lk.lake_id not in flagged]
    if others:
        near = min(others, key=lambda lk: haversine_km(q.lat, q.lon, lk.lat, lk.lon))
        d = haversine_km(q.lat, q.lon, near.lat, near.lon)
        f = pga_plus_1sigma_g(pga_median_g(q.mag, depth, math.hypot(d, depth))) / ref
        say(f"          {len(others)} lake(s) below their alert floor; closest of them: {near.name} "
            f"({d:.0f} km, {f:.0%} of reference, Rank {near.rank} floor {acfg.floor_fraction[near.rank]:.0%})")
    if res:
        a = res[0]
        say(f"  STEP 4  Worked example, {a.lake.name} (Rank {a.lake.rank}):")
        say(f"          epicentral distance (haversine) {a.dist_epi_km:.1f} km; with depth {depth:g} km -> hypocentral {a.dist_hypo_km:.1f} km")
        say(f"          median PGA = {a.pga_median_g:.4f} g;  x 10^{SIGMA_LOG10} = {a.pga_hi_g:.4f} g (+1 sigma)")
        say(f"          {a.pga_hi_g:.4f} g / {ref:g} g reference = {a.fraction:.0%}  ->  {a.level_name} ({a.rule})")
    counts = {}
    for a in res:
        counts[a.level_name] = counts.get(a.level_name, 0) + 1
    say(f"  RESULT  {len(res)} of {len(lakes)} lakes flagged: "
        + (", ".join(f"{n} {k}" for k, n in counts.items()) if counts else "none")
        + ".  Screening level only, not an outburst probability.")
    return res
