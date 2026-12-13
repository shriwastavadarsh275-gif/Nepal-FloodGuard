# nepal_quake

Earthquake monitor for Nepal and surroundings, with screening alerts for the 47 ICIMOD/UNDP (2020)
potentially dangerous glacial lakes.

    python -m nepal_quake                 # monitor + interactive map (http://127.0.0.1:8000)
    python -m nepal_quake list            # stored quakes
    python -m nepal_quake simulate --lat 28.15 --lon 84.71 --mag 7.8 --depth 8   # what-if quake
    python -m nepal_quake demo            # OFFLINE demo: replays the 2015 quakes, opens the map
    python test_nepal_quake.py            # offline tests

## Use it inside your own Python program
Standard library only, Python 3.10+. Importing it starts nothing and prints nothing.

    pip install .            # from the project root (or: pip install -e . while developing)

```python
import nepal_quake as nq

# one-off screening: pure function, no network
for a in nq.assess(lat=28.15, lon=84.71, mag=7.8, depth_km=8):
    print(a.level_name, a.lake.name, round(a.dist_epi_km), f"{a.fraction:.0%}")
nq.assess_dicts(28.15, 84.71, 7.8, 8)         # same, as JSON-ready dicts
nq.nearest_lakes(27.8, 86.7, n=3)             # [(Lake, km), ...]
nq.shaking_at_lake(lake, lat, lon, mag, depth_km)   # PGA at any lake, even below alert level

# live feed into your code (background thread, silent, your callbacks)
mon = nq.QuakeMonitor(on_quake=lambda q: ..., on_lake=lambda q, a: ..., on_error=print,
                      db_path="quakes.db")    # default ":memory:" stores nothing on disk
mon.start(); ...; mon.stop()                  # or: with nq.QuakeMonitor(...) as mon:
```
Callbacks run on the monitor thread; an exception inside one goes to `on_error` and never stops the monitor.
Custom thresholds: `nq.AssessConfig(...)`; custom region or catalogs: `bbox=` and `sources=`. See `examples/embed.py`.
Tests: `python test_nepal_quake.py && python test_integration.py && python test_site.py`. The CLI still works (`python -m nepal_quake`, or `nepal-quake` once installed).

## Offline map of Nepal
`nepal_quake/static/nepal_offline.png` is a basemap (country borders, graticule, main cities, Mt Everest) drawn from Natural Earth
data (public domain, via the npm package `world-atlas`) in **Web Mercator**, then pinned in Leaflet with
`L.imageOverlay(png, [[22,76],[34,92]])`, so it lines up with every latitude/longitude on the site. It is the default in `demo`,
a layer choice ("Offline (bundled)") in the layer control, and the automatic fallback in live mode when street tiles cannot load.
Regenerate it with `tools/make_offline_map.py` (instructions inside). It is a clean vector-style map, not satellite or terrain imagery,
and it gets blurry beyond about zoom 8.
Alignment was checked two ways: all 47 lakes fall in the same country ICIMOD lists for them (21 Nepal, 25 China, 1 India), and the rendered
pixels at Kathmandu, Pokhara, Biratnagar and Nepalgunj are Nepal-coloured while Patna is not.

## Its own website, on a local domain
```
python -m nepal_quake demo --domain                       # http://nepalquake.localhost:8000/   (no setup)
python -m nepal_quake demo --domain nepalquake.test --port 80      # http://nepalquake.test/
python -m nepal_quake run  --domain nepalquake.test --host 0.0.0.0 # live feed, reachable from other devices on your wifi
```
- `*.localhost` names work in Chrome, Edge and Firefox with no setup. For any other name (use `.test`, not `.local`, which macOS
  treats as mDNS and can slow down), the program checks whether it resolves and prints the one-line hosts-file command for your OS if not.
- Port 80 gives an address with no `:8000`; on macOS/Linux it needs `sudo`, on Windows it usually does not.
- `--host 0.0.0.0` also prints your LAN address so phones and other laptops can open it. There is no login, so only do this on a network you trust.
- In code: `nq.demo(domain="nepalquake.test", port=80)`, `mon.serve(domain=...)`, `nq.run(domain=...)`.
- The site also serves `/about` (method, limits, sources), `/health` and the JSON API.
- This is a local address, not public hosting. For a public site, run `mon.wsgi_app()` under gunicorn or waitress behind a reverse proxy with HTTPS, and add authentication if you do not want strangers using it.

## Offline demo (for presentations)
`python -m nepal_quake demo` (or `nq.demo()` in code) needs no internet, database or setup: it replays the 2015 Gorkha,
26 April aftershock and Dolakha quakes, opens the map on "All time", and shows a DEMO MODE banner so nobody mistakes it for live data.
The terminal narrates every step (loading lakes, the shaking equation, per-lake distance, PGA and alert level, a worked example, database writes, each web request); add `--quiet` to silence it, or call `nq.demo(say=print)`. Use the What-if panel for live audience requests. Only the map background tiles need internet; offline the markers and lines still work on a plain grey map.
Event values are the hand-entered ones from `examples/backtest_2015.py` (aftershock time approximate).

## Add the website to your own program
```python
import nepal_quake as nq
nq.run(port=8000, db_path="quakes.db")          # live monitor + website, blocks until Ctrl+C

mon = nq.QuakeMonitor(on_lake=my_fn, db_path="quakes.db").start()
site = mon.serve(port=8000)                     # background; site.url, site.shutdown()
app = mon.wsgi_app()                            # or a WSGI app for gunicorn / waitress / Flask / Django
```
The site has the live map, the lake alerts, and a **What-if quake** panel (click the map, set magnitude and depth,
see which lakes are flagged). JSON endpoints: `/api/quakes`, `/api/lakes`, and
`/api/assess?lat=&lon=&mag=&depth=` (the same result as `nq.assess_dicts`). Leaflet is bundled, so only the
map background tiles need internet. The WSGI app must be mounted at a site root (absolute `/api` and `/static` paths).
There is no authentication; keep it on localhost or behind your own reverse proxy. See `examples/site_demo.py`.

## What the lake alert is (and is not)
Full, linked references for everything below are in **Sources and references** at the end of this file.

It is a **screening level, not a probability of outburst**. Neither the ICIMOD report nor its CSV
evaluates earthquake triggering ("Not evaluated in report"), and no source found gives per-lake probabilities.

| Piece | Source |
|---|---|
| Lakes, ranks I-III, coordinates | ICIMOD/UNDP 2020 CSV (`data/pdgl_47_icimod_2020.csv`) |
| Offline basemap | Natural Earth countries (public domain), packaged by world-atlas (ISC); Leaflet 1.9.4 (BSD-2) is bundled too |
| Shaking estimate (PGA, rock site, median, +1 sigma) | Atkinson & Boore (2003) subduction-interface equation; coefficients checked against OpenQuake. Hough et al. (2016): Gorkha PGA within 200 km consistent with it |
| 0.25 g reference level (**used**) | Laboratory shaking-water-tank experiment on moraine-dam failure (Du et al. 2016, see *Sources and references*), chosen as this project's reference level. It is a model experiment, not a field-validated failure level |
| 0.5 g | 2026 moraine dam stability study, High Mountain Asia (idealised slope failure). No longer the reference; set `AssessConfig(failure_pga_g=0.5)` to restore |

## Lake attributes added to the CSV (extra columns)
The ICIMOD report itself gives **no per-lake altitude, area or volume** (Table 3.2 lists them as database fields, but only
Table 5.6 text is published). Values below come from published surveys, one source per row (`Data_Source` column); blank = not found.

| Lake | Elevation | Area | Volume | Source |
|---|---|---|---|---|
| Imja Tsho | 5007.7 m | 1.28 km2 (2014) | 78.4 million m3 (2014 survey, 150 m deep) | Rounce 2016 HESS; Haritashya 2018 Remote Sens. |
| Lower Barun | 4550 m | 1.80 km2 (2017) | 112.3 million m3 (2015 survey, 205 m deep) | Haritashya 2018 |
| Thulagi | 4014.8 m | 0.89 km2 (2017) | 36.1 million m3 (2017 survey, 76 m deep) | Rounce 2016; Haritashya 2018 |
| Tsho Rolpa | 4527.8 m | 1.54 km2 (2016) | not found | Rounce 2016; "State of six dangerous glacial lakes" 2019 |
| Lumding | 4819.3 m | not found | not found | Rounce 2016 |

The other 42 lakes have no published survey that I could find. Values are snapshots; these lakes keep growing.
`Water_Level_Lowered` (4 lakes) and `Report_Features` (keywords read from the report's Table 5.6 text) come from the ICIMOD report.
**These fields are shown in alerts and map popups only. They do not change the alert level**: shaking at a lake depends on
magnitude, depth and distance, not on lake size. Volume tells you what is at stake if a lake fails, not how likely failure is.

## Choices made by this program (not from a source; edit `AssessConfig` in `assess.py`)
- Alert floor per rank as a fraction of the 0.25 g reference: Rank I 10%, II 20%, III 30%. NOTICE = floor reached; APPROACHING >= 50%; AT THRESHOLD >= 100% (using +1 sigma).
- Depth assumed 10 km when the catalog has none.
- M >= 7: rupture length is not modelled, so every lake within 200 km gets at least REVIEW.

## Known limitations
- Atkinson & Boore is a subduction-zone equation; Nepal-specific equations don't exist yet. Near the source it is least certain, and it saturates: an M8 directly under a lake gives about 80% of 0.25 g (40% of 0.5 g), and the highest value reachable in the physically sensible parameter range (M<=8.5, depth 2-30 km) is about 112%. **AT THRESHOLD (>=100%) fires only for extreme near-source M8+ scenarios; APPROACHING (>=50%) for large quakes within a few tens of km of a lake.**
- Distance: the equation is defined for nearest distance to the rupture; this program uses hypocentral distance. For a large quake this underestimates shaking at lakes far along the rupture (see Testing: Gorkha, Rolpa 11% vs up to ~30%).
- Rock-site estimate; moraine amplification, slope effects, landslides and ice avalanches are not modelled.
- In 2015 the M7.8 Gorkha quake caused no clear outburst floods, so alerts mean "review", not "expect a flood".
- Not a replacement for official warnings (DHM Nepal, ICIMOD, NSC).

## Testing (run `python test_nepal_quake.py && python test_integration.py`; backtest: `python examples/backtest_2015.py`)
- Data: all 47 IDs, ranks (31/12/4), countries (25/21/1), basins (42/3/2) match the ICIMOD report; IDs agree with coordinates.
- Equation: coefficients, distance term and caps match the OpenQuake `AtkinsonBoore2003SInter` source; Hough et al. (2016) found it consistent with Gorkha PGA within 200 km of the rupture.
- Backtest (2015): Gorkha M7.8 flags 29 lakes (16 REVIEW, 12 NOTICE, 1 APPROACHING: Thulagi at ~69% of 0.25 g); Dolakha M7.3 flags 44 (42 REVIEW, 2 APPROACHING: Tsho Rolpa and one unnamed Rank I lake at ~55%). Kargel et al. (2016) surveyed 491 lakes after Gorkha and found no outburst, so nothing contradicts the output. **This is one event with no positive case, so it shows the program does not cry wolf, not that it can detect danger.** Event parameters in the script are standard catalog values entered by hand; check against USGS before citing.
- Fixed during testing: same-catalog aftershocks were dropped as "duplicates"; NaN/huge `days` crashed API handlers; catalog text was not HTML-escaped in the map; `once` printed a traceback offline.

## Sources and references
Everything this project borrowed from, with links. Where a source was found only through a search or a secondary page, the entry says so.

### Lake inventory and hazard ranks
- Bajracharya, S. R., Maharjan, S. B., Shrestha, F., Sherpa, T. C., et al. (2020). *Inventory of glacial lakes and identification of potentially dangerous glacial lakes in the Koshi, Gandaki, and Karnali river basins of Nepal, the Tibet Autonomous Region of China, and India.* Research Report, ICIMOD and UNDP. The 47 lakes, ranks I-III, basins and countries in `data/pdgl_47_icimod_2020.csv` come from here.
  - Report PDF: <https://nepal.un.org/sites/default/files/2020-10/Inventory_Glacial_Lakes_2020_Full2.pdf>
  - UNDP publication page: <https://www.undp.org/nepal/publications/inventory-glacial-lakes>
  - ICIMOD summary (31 Rank I, 12 Rank II, 4 Rank III): <https://icimod.org/new-glacial-lake-inventory-report-released-47-potentially-dangerous-glacial-lakes-ranked>
  - Press release (25 lakes in China, 21 in Nepal, 1 in India; 42 in the Koshi basin): <https://www.undp.org/nepal/press-releases/report-icimod-and-undp-identifies-potentially-dangerous-glacial-lakes-koshi-gandaki-and-karnali-river-basins>

### Per-lake elevation, area, volume (extra CSV columns)
- Rounce, D. R., McKinney, D. C., Lala, J. M., Byers, A. C., & Watson, C. S. (2016). A new remote hazard and risk assessment framework for glacial lakes in the Nepal Himalaya. *Hydrology and Earth System Sciences*, 20, 3455-3475. <https://doi.org/10.5194/hess-20-3455-2016>
- Haritashya, U. K., Kargel, J. S., Shugar, D. H., et al. (2018). Evolution and controls of large glacial lakes in the Nepal Himalaya. *Remote Sensing*, 10(5), 798. <https://doi.org/10.3390/rs10050798> (Imja, Lower Barun and Thulagi depth, area and volume surveys)
- Khadka, N., Zhang, G., & Chen, W. (2019). The state of six dangerous glacial lakes in the Nepalese Himalaya. *Terrestrial, Atmospheric and Oceanic Sciences*, 30(1), 63-72. Abstract: <https://doaj.org/article/585babbcf29c4b49915b4916f6771f88> (cited in the CSV `Data_Source` column as "State of six dangerous glacial lakes" 2019, for the Tsho Rolpa area)

### Shaking estimate
- Atkinson, G. M., & Boore, D. M. (2003). Empirical ground-motion relations for subduction-zone earthquakes and their application to Cascadia and other regions. *Bulletin of the Seismological Society of America*, 93(4), 1703-1729. <https://doi.org/10.1785/0120020156> (USGS record: <https://pubs.usgs.gov/publication/70025802>; author copy: <https://w.daveboore.com/pubs_online/subduction_equations.pdf>)
  - Erratum: Atkinson & Boore (2008), *BSSA* 98(5), 2567-2569 (the OpenQuake documentation points to it).
- OpenQuake (GEM Foundation), class `AtkinsonBoore2003SInter`, used to check the coefficients and caps in `gmpe.py`: <https://docs.openquake.org/oq-engine/master/manual/_modules/openquake/hazardlib/gsim/atkinson_boore_2003.html>
- Hough, S. E., Martin, S. S., Gahalaut, V., Joshi, A., Landes, M., & Bossu, R. (2016). A comparison of observed and predicted ground motions from the 2015 Mw 7.8 Gorkha, Nepal, earthquake. *Natural Hazards*, 84(3), 1661-1684. <https://doi.org/10.1007/s11069-016-2505-8> (PGA within 200 km of the rupture is consistent with the Atkinson & Boore equation; beyond 200 km macroseismic PGA runs higher)

### Reference levels and backtest
- 0.5 g: Quincey, D. J., Chan, D. Y. K., Gelder, J. T., Quincey, K., Stevenson, R. E., & Vasconi, T. (2026). A practical approach to assessing moraine dam stability in High Mountain Asia. *npj Natural Hazards*. <https://doi.org/10.1038/s44304-026-00241-4> (open version: <https://www.nature.com/articles/s44304-026-00241-4>). Idealised moraine slope; PGA above 0.5 g needed for failure.
- 0.25 g (the level actually used): Du, C., Yao, L., Huang, Y., Yan, J., & Shakya, S. (2016). Effects of seismic surge waves and implications for moraine-dammed lake outburst. *Frontiers of Earth Science*, 10(3), 570-577. <https://doi.org/10.1007/s11707-015-0533-4> (journal page: <https://journal.hep.com.cn/fesci/EN/10.1007/s11707-015-0533-4>). A model experiment on a shaking table with a water tank, not a field measurement. The two reference levels disagree (0.25 g here, 0.5 g in Quincey et al.), which is why the README calls 0.25 g the cautious choice. **Check before citing:** the accessible text of the paper (abstract, introduction, test table) does not show the 0.25 g figure itself; its tests ran up to 0.6 g and it reports surge-wave height against PGA. The full PDF was not readable here, so confirm the 0.25 g statement in the paper. The journal page also carries retraction wording that could not be confirmed (other papers cite it normally), so check its status with the publisher.
- Kargel, J. S., Leonard, G. J., Shugar, D. H., Haritashya, U. K., et al. (2016). Geomorphic and geologic controls of geohazards induced by Nepal's 2015 Gorkha earthquake. *Science*, 351(6269), aac8353. <https://doi.org/10.1126/science.aac8353> (491 glacial lakes surveyed, no earthquake-caused outburst seen in satellite imagery)
- 2015 event parameters (Gorkha, Dolakha, 26 April aftershock) were entered by hand from catalog values; check them against the USGS event pages before citing.

### Earthquake catalogs (live mode)
- USGS FDSN Event Web Service: <https://earthquake.usgs.gov/fdsnws/event/1/>, documentation <https://earthquake.usgs.gov/fdsnws/event/1/docs.html>
- EarthScope (formerly IRIS) FDSN event service, the first two entries in `config.py`. **Note:** EarthScope's documentation page for this service (<https://service.iris.edu/fdsnws/event/1>) says it is deprecated and retired, and points users to the USGS and ISC services. The monitor falls back to USGS when the first two fail, so it keeps working, but you may want to drop them or add ISC (<http://www.isc.ac.uk/fdsnws/event/1/>).

### Map and web front end
- Natural Earth (public domain), country borders used for the offline basemap: <https://www.naturalearthdata.com/about/terms-of-use/>
- world-atlas (TopoJSON redistribution of Natural Earth, `countries-10m.json`): <https://github.com/topojson/world-atlas> and <https://www.npmjs.com/package/world-atlas>
- Leaflet 1.9.4 (BSD-2-Clause, bundled in `static/`, licence in `static/LEAFLET_LICENSE.txt`): <https://leafletjs.com/> and <https://github.com/Leaflet/Leaflet>
- OpenStreetMap street tiles, loaded live. Data (c) OpenStreetMap contributors, ODbL: <https://www.openstreetmap.org/copyright>. The public tile servers have their own usage policy (linked from that page).
- OpenTopoMap tiles, loaded live. Map data (c) OpenStreetMap contributors and SRTM; style (c) OpenTopoMap, CC-BY-SA: <https://opentopomap.org/about> and <https://wiki.openstreetmap.org/wiki/OpenTopoMap>

### Not a source
Nothing here replaces official warnings. For real alerts follow DHM Nepal, ICIMOD and the National Seismological Centre.
