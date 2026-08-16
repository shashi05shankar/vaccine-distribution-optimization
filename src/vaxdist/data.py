"""Load the processed, committed model inputs (built by scripts/build_data.py)."""

from __future__ import annotations

import pandas as pd

from vaxdist import config as C


def load_demand_points() -> pd.DataFrame:
    """Sub-district demand points: sdt_code, dist_code, name, latitude, longitude,
    child_pop, annual_doses (real Census-2011 population x labeled dose multiplier)."""
    return pd.read_parquet(C.DEMAND_POINTS_PARQUET)


def load_candidate_dvs() -> pd.DataFrame:
    """Candidate District Vaccine Stores (district HQs): dist_code, name, latitude,
    longitude, district_child_pop, district_doses."""
    return pd.read_parquet(C.CANDIDATE_DVS_PARQUET)


def load_manufacturers() -> pd.DataFrame:
    """Vaccine manufacturers: name, city, latitude, longitude, capacity_share,
    capacity_doses."""
    return pd.read_parquet(C.MANUFACTURERS_PARQUET)
