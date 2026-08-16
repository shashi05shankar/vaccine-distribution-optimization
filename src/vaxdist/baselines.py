"""Naive baselines, so the optimisation reports a defensible % improvement.

Stage 1 baseline -- "put a store in the 12 biggest districts": choose the DVS with the
highest district demand, then assign every sub-district to its nearest open DVS. Compared
against the p-median locations under the *same* nearest-assignment rule, this isolates the
value of *where* the stores are placed.

Stage 2 baseline -- "everyone ships from their nearest plant, first-come first-served":
a capacity-respecting nearest-first greedy. The nearest plants overload, later DVS spill to
farther plants; the transportation LP improves on the resulting cost.
"""

from __future__ import annotations

import pandas as pd

from vaxdist import config as C
from vaxdist.geo import distance_matrix


def nearest_weighted_distance(
    demand: pd.DataFrame, dvs_coords: pd.DataFrame, *, circuity: float = C.ROAD_CIRCUITY_FACTOR
) -> float:
    """Dose-weighted mean distance (km) when each demand point uses its nearest DVS."""
    dist = distance_matrix(
        dvs_coords, demand, id_col_o="dist_code", id_col_d="sdt_code", circuity=circuity
    )  # rows=DVS, cols=demand
    nearest_km = dist.min(axis=0).to_numpy()             # per demand point
    w = demand.set_index("sdt_code").loc[dist.columns, "annual_doses"].to_numpy()
    return float((nearest_km * w).sum() / w.sum())


def baseline_dvs_by_demand(candidates: pd.DataFrame, num_dvs: int = C.NUM_DVS) -> list[int]:
    """Naive DVS set: the num_dvs districts with the largest district demand."""
    return (
        candidates.sort_values("district_doses", ascending=False)
        .head(num_dvs)["dist_code"]
        .tolist()
    )


def greedy_flow_cost(
    manufacturers: pd.DataFrame,
    dvs: pd.DataFrame,
    *,
    transport_rate: float = C.TRANSPORT_RATE_INR_PER_DOSE_PER_KM,
    buffer_fraction: float = C.BUFFER_STOCK_FRACTION,
    circuity: float = C.ROAD_CIRCUITY_FACTOR,
) -> float:
    """Transport cost (INR) of a capacity-respecting nearest-first greedy assignment.
    DVS are served largest-first; each draws from the nearest plant with capacity left."""
    dist = distance_matrix(
        manufacturers, dvs, id_col_o="name", id_col_d="dist_code", circuity=circuity
    )
    cap = manufacturers.set_index("name")["capacity_doses"].to_dict()
    remaining = dict(cap)
    req = {r.dist_code: r.demand_doses * (1 + buffer_fraction) for r in dvs.itertuples()}
    order = sorted(req, key=req.get, reverse=True)         # largest DVS first
    cost = 0.0
    for d in order:
        need = req[d]
        plants = dist[d].sort_values().index                # nearest plant first
        for m in plants:
            if need <= 1e-9:
                break
            take = min(need, remaining[m])
            if take <= 0:
                continue
            cost += transport_rate * float(dist.at[m, d]) * take
            remaining[m] -= take
            need -= take
        if need > 1e-6:
            raise RuntimeError("Greedy baseline ran out of capacity -- infeasible.")
    return float(cost)
