"""Replay the 2015 Nepal earthquakes through the lake screening. Parameters entered by hand (verify against USGS)."""
import nepal_quake as nq

EVENTS = {  # name: (lat, lon, depth_km, Mw)
    "Gorkha 2015-04-25": (28.231, 84.731, 8.2, 7.8),
    "Dolakha 2015-05-12": (27.809, 86.066, 15.0, 7.3),
    "Aftershock 2015-04-26": (27.77, 85.97, 22.0, 6.7),
}
for name, (lat, lon, depth, mag) in EVENTS.items():
    hits = nq.assess(lat, lon, mag, depth)
    print(f"\n{name} M{mag}: {len(hits)} lake(s) flagged")
    for a in hits[:5]:
        print(f"  {a.level_name:8s} {a.lake.name[:24]:24s} rank {a.lake.rank}  {a.dist_epi_km:4.0f} km  {a.fraction:4.0%} of 0.25 g")
print("\nObserved: no earthquake-caused outburst floods (Kargel et al. 2016, Science 351:aac8353; 491 lakes surveyed).")
