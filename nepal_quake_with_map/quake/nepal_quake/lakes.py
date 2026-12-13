"""Load the 47 ICIMOD/UNDP (2020) potentially dangerous glacial lakes (PDGLs)."""
import csv
from dataclasses import dataclass, asdict
from pathlib import Path

DEFAULT_CSV = Path(__file__).parent / "data" / "pdgl_47_icimod_2020.csv"


@dataclass
class Lake:
    lake_id: str      # GLIMS id
    name: str
    rank: str         # "I" | "II" | "III"  (I = highest hazard, per the report)
    basin: str
    sub_basin: str
    country: str
    lat: float
    lon: float
    description: str
    elevation_m: float | None = None
    area_km2: float | None = None
    volume_mm3: float | None = None      # million m3, surveyed
    max_depth_m: float | None = None
    volume_year: int | None = None
    water_lowered: str = ""
    features: str = ""
    data_source: str = ""

    def as_dict(self):
        return asdict(self)


def _f(x):
    x = (x or "").strip()
    return float(x) if x else None


def load_lakes(path=DEFAULT_CSV) -> list[Lake]:
    lakes = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            name = r["Lake_Name"].strip()
            lakes.append(Lake(
                lake_id=r["GLIMS_ID"].strip(),
                name=name if name.lower() != "unnamed" else f"Unnamed ({r['GLIMS_ID'].strip()})",
                rank=r["Hazard_Rank"].replace("Rank", "").strip(),
                basin=r["Major_Basin"].strip(), sub_basin=r["Sub_Basin"].strip(),
                country=r["Country"].strip(),
                lat=float(r["Latitude_N"]), lon=float(r["Longitude_E"]),
                description=r["Hazard_Description"].strip(),
                elevation_m=_f(r.get("Elevation_m")), area_km2=_f(r.get("Area_km2")),
                volume_mm3=_f(r.get("Volume_Mm3")), max_depth_m=_f(r.get("Max_Depth_m")),
                volume_year=int(_f(r.get("Volume_Year"))) if _f(r.get("Volume_Year")) else None,
                water_lowered=(r.get("Water_Level_Lowered") or "").strip(),
                features=(r.get("Report_Features") or "").strip(),
                data_source=(r.get("Data_Source") or "").strip(),
            ))
    if len(lakes) != 47 or any(l.rank not in ("I", "II", "III") for l in lakes):
        raise ValueError("lake CSV does not look like the 47-lake ICIMOD list")
    return lakes
