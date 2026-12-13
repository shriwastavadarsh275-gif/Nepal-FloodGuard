# nepal_quake

Earthquake monitor for Nepal and surroundings, with screening alerts for the 47 ICIMOD/UNDP (2020)
potentially dangerous glacial lakes.

    python -m nepal_quake                 # monitor + interactive map (http://127.0.0.1:8000)
    python -m nepal_quake list            # stored quakes
    python -m nepal_quake simulate --lat 28.15 --lon 84.71 --mag 7.8 --depth 8   # what-if quake
    python test_nepal_quake.py            # offline tests

## What the lake alert is (and is not)
It is a **screening level, not a probability of outburst**. Neither the ICIMOD report nor its CSV
evaluates earthquake triggering ("Not evaluated in report"), and no source found gives per-lake probabilities.

| Piece | Source |
|---|---|
| Lakes, ranks I-III, coordinates | ICIMOD/UNDP 2020 CSV (`data/pdgl_47_icimod_2020.csv`) |
| Shaking estimate (PGA, rock site, median, +1 sigma) | Atkinson & Boore (2003) subduction-interface equation; coefficients checked against OpenQuake. Hough et al. (2016): Gorkha PGA within 200 km consistent with it |
| 0.5 g reference level | 2026 moraine dam stability study, High Mountain Asia (idealised steady-state moraine slope; failure needs PGA > 0.5 g) |
| 0.25 g lab-experiment threshold | **Not used** (dropped at user's request) |

## Choices made by this program (not from a source; edit `AssessConfig` in `assess.py`)
- Alert floor per rank as a fraction of 0.5 g: Rank I 10%, II 20%, III 30%. NOTICE = floor reached; APPROACHING >= 50%; AT THRESHOLD >= 100% (using +1 sigma).
- Depth assumed 10 km when the catalog has none.
- M >= 7: rupture length is not modelled, so every lake within 200 km gets at least REVIEW.

## Known limitations
- Atkinson & Boore is a subduction-zone equation; Nepal-specific equations don't exist yet. Near the source it is least certain, and it saturates: even an M8 directly under a lake gives about 41% of 0.5 g, so AT THRESHOLD is very hard to reach.
- Rock-site estimate; moraine amplification, slope effects, landslides and ice avalanches are not modelled.
- In 2015 the M7.8 Gorkha quake caused no clear outburst floods, so alerts mean "review", not "expect a flood".
- Not a replacement for official warnings (DHM Nepal, ICIMOD, NSC).
