"""Nepal earthquake monitor + glacial-lake screening. Import is side-effect free.

    import nepal_quake as nq
    nq.assess(lat=28.15, lon=84.71, mag=7.8, depth_km=8)
    nq.QuakeMonitor(on_quake=..., on_lake=...).start()
See nepal_quake.api for details.
"""
from .api import *            # noqa: F401,F403
from .api import __all__      # noqa: F401

__version__ = "0.4.0"
