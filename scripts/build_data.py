"""Build the real, processed model inputs for the vaccine-distribution study.

Sources (all REAL, public):
  * Sub-district & district HEADQUARTER coordinates -- datta07/INDIAN-SHAPEFILES
    ("MADHYA PRADESH Sub District Hq.geojson", "... District Hq.geojson"). Each point
    carries Census-2011 codes STCODE11 / DTCODE11 / SDTCODE11, so the population join is
    exact (no fuzzy name matching).
  * Age 0-6 child population per sub-district -- Census 2011 Primary Census Abstract
    (unabombi/census2011), one xlsx per district, column ``P_06`` on the ``SUB-DISTRICT`` /
    ``TRU == 'Total'`` rows. ``Subdistt`` == int(SDTCODE11).

Raw files live under data/raw/ (NOT committed; see README for how to re-fetch). This script
writes the three committed parquets under data/processed/.

Demand model (REAL population x LABELED multiplier): annual doses = P_06 x
DOSES_PER_CHILD_PER_YEAR. The multiplier is an assumption in config.py; the population is real.

Run:  python scripts/build_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from vaxdist import config as C

RAW = C.DATA_RAW
MP_PCA_DIR = RAW / "mp_pca"
SUBDIST_HQ_GEOJSON = RAW / "mp_subdistrict_hq.geojson"
DIST_HQ_GEOJSON = RAW / "mp_district_hq.geojson"


def _load_hq_points(path: Path) -> pd.DataFrame:
    """Flatten a point-geojson of HQ locations into a lat/lon table with its properties."""
    gj = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for feat in gj["features"]:
        lon, lat = feat["geometry"]["coordinates"][:2]
        props = dict(feat["properties"])
        props["longitude"] = float(lon)
        props["latitude"] = float(lat)
        rows.append(props)
    return pd.DataFrame(rows)


def _subdistrict_population() -> pd.DataFrame:
    """Read every MP district PCA xlsx, keep SUB-DISTRICT / Total rows, return child pop."""
    frames = []
    for xlsx in sorted(MP_PCA_DIR.glob("*.xlsx")):
        df = pd.read_excel(xlsx)
        sd = df[(df["Level"] == "SUB-DISTRICT") & (df["TRU"] == "Total")]
        frames.append(sd[["State", "District", "Subdistt", "Name", "TOT_P", "P_06"]])
    out = pd.concat(frames, ignore_index=True)
    out = out.rename(columns={"Subdistt": "sdt_code", "District": "dist_code"})
    out["sdt_code"] = out["sdt_code"].astype(int)
    out["dist_code"] = out["dist_code"].astype(int)
    return out


def _district_population() -> pd.DataFrame:
    frames = []
    for xlsx in sorted(MP_PCA_DIR.glob("*.xlsx")):
        df = pd.read_excel(xlsx)
        d = df[(df["Level"] == "DISTRICT") & (df["TRU"] == "Total")]
        frames.append(d[["District", "Name", "TOT_P", "P_06"]])
    out = pd.concat(frames, ignore_index=True).rename(columns={"District": "dist_code"})
    out["dist_code"] = out["dist_code"].astype(int)
    return out


def build() -> None:
    C.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

    # --- Demand points: sub-district HQ coords JOIN Census P_06 on census code ----------
    sub_hq = _load_hq_points(SUBDIST_HQ_GEOJSON)
    sub_hq["sdt_code"] = sub_hq["SDTCODE11"].astype(int)
    sub_hq["dist_code"] = sub_hq["DTCODE11"].astype(int)
    pop = _subdistrict_population()

    demand = sub_hq.merge(pop[["sdt_code", "P_06", "TOT_P"]], on="sdt_code", how="inner")
    matched, total_hq, total_pca = len(demand), len(sub_hq), len(pop)
    demand = demand.rename(
        columns={"NAME11": "name", "P_06": "child_pop", "TOT_P": "total_pop"}
    )
    demand["annual_doses"] = demand["child_pop"] * C.DOSES_PER_CHILD_PER_YEAR
    demand = demand[
        ["sdt_code", "dist_code", "name", "dtname", "latitude", "longitude",
         "child_pop", "total_pop", "annual_doses"]
    ].sort_values("sdt_code").reset_index(drop=True)

    # --- Candidate DVS: district HQ coords + district-total child population -------------
    dist_hq = _load_hq_points(DIST_HQ_GEOJSON)
    dist_hq["dist_code"] = dist_hq["DTCODE11"].astype(int)
    dpop = _district_population()
    cand = dist_hq.merge(dpop[["dist_code", "P_06"]], on="dist_code", how="left")
    cand = cand.rename(columns={"DTNAME": "name", "P_06": "district_child_pop"})
    # demand actually assigned in the model = sum of matched sub-district doses per district
    dvs_demand = demand.groupby("dist_code")["annual_doses"].sum().rename("district_doses")
    cand = cand.merge(dvs_demand, on="dist_code", how="left")
    cand = cand[
        ["dist_code", "name", "latitude", "longitude", "district_child_pop", "district_doses"]
    ].sort_values("dist_code").reset_index(drop=True)

    # --- Manufacturers: real coords, capacity sized to total demand (labeled assumption) --
    total_doses = float(demand["annual_doses"].sum())
    total_supply = C.SUPPLY_TO_DEMAND_RATIO * total_doses
    mfr = pd.DataFrame(
        [
            {
                "name": m.name, "city": m.city,
                "latitude": m.latitude, "longitude": m.longitude,
                "capacity_share": m.capacity_share,
            }
            for m in C.MANUFACTURERS
        ]
    )
    mfr["capacity_share"] = mfr["capacity_share"] / mfr["capacity_share"].sum()
    mfr["capacity_doses"] = mfr["capacity_share"] * total_supply

    # --- Write -------------------------------------------------------------------------
    demand.to_parquet(C.DEMAND_POINTS_PARQUET, index=False)
    cand.to_parquet(C.CANDIDATE_DVS_PARQUET, index=False)
    mfr.to_parquet(C.MANUFACTURERS_PARQUET, index=False)

    print(f"Sub-district HQ points: {total_hq} | PCA sub-districts: {total_pca} "
          f"| matched demand points: {matched} ({matched / total_hq:.1%})")
    print(f"Candidate DVS (district HQs): {len(cand)}")
    print(f"Manufacturers: {len(mfr)} | total annual doses (real pop x {C.DOSES_PER_CHILD_PER_YEAR}): "
          f"{total_doses:,.0f} | total supply capacity: {total_supply:,.0f}")
    print(f"Wrote:\n  {C.DEMAND_POINTS_PARQUET}\n  {C.CANDIDATE_DVS_PARQUET}\n  {C.MANUFACTURERS_PARQUET}")


if __name__ == "__main__":
    build()
