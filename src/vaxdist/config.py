"""Central configuration: geography, model size, and all labeled assumptions.

REAL vs ASSUMED (kept explicit per the project's hard rule -- never a README/resume
metric that wasn't computed from real data):
  * REAL   : node coordinates (GADM boundary centroids), child population (Census 2011),
             manufacturer plant cities, great-circle distances between them.
  * ASSUMED: the per-child dose multiplier, per-km transport rate, per-dose holding rate,
             buffer-stock fraction, and manufacturer annual capacities. Every assumed
             number lives here, is surfaced in the Streamlit sidebar, and is labeled as an
             assumption in the README. The real quantities they multiply are what make the
             optimization defensible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"

DEMAND_POINTS_PARQUET = DATA_PROCESSED / "demand_points.parquet"
CANDIDATE_DVS_PARQUET = DATA_PROCESSED / "candidate_dvs.parquet"
MANUFACTURERS_PARQUET = DATA_PROCESSED / "manufacturers.parquet"


# --------------------------------------------------------------------------------------
# Geography & model size (config-driven; swap STATE to re-target the study)
# --------------------------------------------------------------------------------------
STATE = "MadhyaPradesh"          # GADM NAME_1, spaces stripped; e.g. "UttarPradesh", "Bihar"
STATE_GADM_NAME_1 = "Madhya Pradesh"  # exact GADM NAME_1 string for filtering
NUM_DVS = 12                     # P: District Vaccine Stores to open (senior's project used 12)


# --------------------------------------------------------------------------------------
# Demand assumption (REAL population x ASSUMED schedule)
# --------------------------------------------------------------------------------------
# Universal Immunization Programme delivers a multi-dose infant schedule (BCG, OPV x4,
# Penta x3, Rota x3, MR x2, ...). ~10-12 injectable/oral doses per fully-immunized child
# in the first ~16 months is a documented programmatic figure; we use it as a stated
# multiplier on the REAL Census-2011 age 0-6 child population to get annual dose demand.
DOSES_PER_CHILD_PER_YEAR = 11.0  # ASSUMPTION (labeled)


# --------------------------------------------------------------------------------------
# Cost assumptions (all labeled; multiply REAL haversine distances / REAL demand)
# --------------------------------------------------------------------------------------
TRANSPORT_RATE_INR_PER_DOSE_PER_KM = 0.02   # ASSUMPTION: refrigerated ~INR/dose/km
HOLDING_RATE_INR_PER_DOSE = 1.5             # ASSUMPTION: cold-chain buffer holding, INR/dose/yr
BUFFER_STOCK_FRACTION = 0.25                # ASSUMPTION: target safety buffer at each DVS
ROAD_CIRCUITY_FACTOR = 1.2                  # ASSUMPTION: road / great-circle ratio, intercity India

# Stage-1 DVS capacity: each opened DVS can serve at most this multiple of the state's
# average per-DVS demand (keeps the p-median capacitated / realistic, not a pure star).
DVS_CAPACITY_SLACK = 2.0                    # ASSUMPTION: cap = slack * (total_demand / NUM_DVS)


# --------------------------------------------------------------------------------------
# Manufacturers -- REAL plant/HQ cities (coordinates are city centroids, labeled as such).
# Capacity shares are ASSUMPTIONS (relative plant scale), normalized at load time so total
# supply comfortably covers total demand. Serum Institute is deliberately the largest.
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Manufacturer:
    name: str
    city: str
    latitude: float
    longitude: float
    capacity_share: float  # ASSUMPTION (relative), normalized to demand at load time


MANUFACTURERS: list[Manufacturer] = [
    Manufacturer("Serum Institute of India", "Pune",        18.5204, 73.8567, 0.35),
    Manufacturer("Bharat Biotech",           "Hyderabad",   17.3850, 78.4867, 0.18),
    Manufacturer("Biological E. Limited",    "Hyderabad",   17.4399, 78.3489, 0.12),
    Manufacturer("Indian Immunologicals",    "Hyderabad",   17.3616, 78.4747, 0.10),
    Manufacturer("Zydus (Cadila)",           "Ahmedabad",   23.0225, 72.5714, 0.10),
    Manufacturer("Panacea Biotec",           "Baddi",       30.9578, 76.7914, 0.08),
    Manufacturer("BIBCOL",                   "Bulandshahr", 28.4069, 77.8498, 0.07),
]

# Total supply = SUPPLY_TO_DEMAND_RATIO * total annual demand, split by capacity_share.
SUPPLY_TO_DEMAND_RATIO = 1.4  # ASSUMPTION: national capacity exceeds one state's demand


@dataclass
class RunConfig:
    """Bundles the knobs the Streamlit app / scripts can override at run time."""

    state_gadm_name_1: str = STATE_GADM_NAME_1
    num_dvs: int = NUM_DVS
    doses_per_child_per_year: float = DOSES_PER_CHILD_PER_YEAR
    transport_rate: float = TRANSPORT_RATE_INR_PER_DOSE_PER_KM
    holding_rate: float = HOLDING_RATE_INR_PER_DOSE
    buffer_fraction: float = BUFFER_STOCK_FRACTION
    circuity: float = ROAD_CIRCUITY_FACTOR
    dvs_capacity_slack: float = DVS_CAPACITY_SLACK
    supply_to_demand_ratio: float = SUPPLY_TO_DEMAND_RATIO
    manufacturers: list[Manufacturer] = field(default_factory=lambda: list(MANUFACTURERS))
