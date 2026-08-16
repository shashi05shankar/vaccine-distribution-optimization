"""Stage 2 -- manufacturer -> DVS supply (capacitated transportation + holding, Gurobi).

Given the P District Vaccine Stores chosen in Stage 1 and their aggregated annual demand,
route supply from the real manufacturers at minimum transport cost, meeting each DVS's
demand plus a mandated safety-stock buffer, without exceeding any manufacturer's capacity.

Sets:        M = manufacturers            D = chosen DVS (from Stage 1)
Parameters:  s_m   = annual dose capacity of manufacturer m
             q_d   = annual dose demand at DVS d (Stage-1 aggregated)
             b_d   = q_d * buffer_fraction                 (safety stock to hold)
             c_md  = transport_rate * road_km(m, d)        (INR per dose)
             h_d   = holding_rate                          (INR per dose held / yr)
Variables:   f_md >= 0   doses shipped m -> d
Objective:   min  sum_md c_md * f_md            (transport)
                 + sum_d  h_d * b_d              (holding of the required buffer)
Constraints: sum_m f_md = q_d + b_d   for all d   (meet demand + buffer)
             sum_d f_md <= s_m        for all m   (manufacturer capacity)

The transport term is the real optimisation (which plant serves which store); the holding
term prices the buffer policy each store must carry. Matches the senior's "optimized
transportation and holding costs between manufacturers and the chosen DVS".
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from vaxdist import config as C
from vaxdist.geo import distance_matrix


@dataclass
class FlowSolution:
    flows: pd.DataFrame          # manufacturer, dist_code, doses, dist_km, transport_cost
    dvs_summary: pd.DataFrame    # dist_code, demand, buffer, received, holding_cost
    mfr_util: pd.DataFrame       # manufacturer, shipped, capacity, utilization
    transport_cost: float
    holding_cost: float
    total_cost: float
    status: str


def solve_flow(
    manufacturers: pd.DataFrame,
    dvs: pd.DataFrame,
    *,
    transport_rate: float = C.TRANSPORT_RATE_INR_PER_DOSE_PER_KM,
    holding_rate: float = C.HOLDING_RATE_INR_PER_DOSE,
    buffer_fraction: float = C.BUFFER_STOCK_FRACTION,
    circuity: float = C.ROAD_CIRCUITY_FACTOR,
    log: bool = False,
) -> FlowSolution:
    """`dvs` must have columns: dist_code, latitude, longitude, demand_doses."""
    import gurobipy as gp
    from gurobipy import GRB

    dist = distance_matrix(
        manufacturers, dvs, id_col_o="name", id_col_d="dist_code", circuity=circuity
    )  # rows=manufacturer, cols=dist_code
    M = list(dist.index)
    D = list(dist.columns)
    cap = manufacturers.set_index("name")["capacity_doses"].to_dict()
    q = dvs.set_index("dist_code")["demand_doses"].to_dict()
    buf = {d: q[d] * buffer_fraction for d in D}
    dmat = {(m, d): float(dist.at[m, d]) for m in M for d in D}

    model = gp.Model("mfr_to_dvs_flow")
    model.Params.OutputFlag = 1 if log else 0

    f = model.addVars(M, D, lb=0.0, name="f")
    model.setObjective(
        gp.quicksum(transport_rate * dmat[(m, d)] * f[m, d] for m in M for d in D),
        GRB.MINIMIZE,
    )
    for d in D:
        model.addConstr(gp.quicksum(f[m, d] for m in M) == q[d] + buf[d], f"demand_{d}")
    for m in M:
        model.addConstr(gp.quicksum(f[m, d] for d in D) <= cap[m], f"cap_{m}")

    model.optimize()
    if model.SolCount == 0:
        raise RuntimeError(f"Stage-2 infeasible (status {model.Status}). "
                           "Total capacity may be below demand+buffer.")

    rows = []
    for m in M:
        for d in D:
            v = f[m, d].X
            if v > 1e-6:
                rows.append((m, d, v, dmat[(m, d)], transport_rate * dmat[(m, d)] * v))
    flows = pd.DataFrame(rows, columns=["manufacturer", "dist_code", "doses",
                                        "dist_km", "transport_cost"])

    holding_cost = holding_rate * sum(buf.values())
    dvs_summary = pd.DataFrame(
        [(d, q[d], buf[d], q[d] + buf[d], holding_rate * buf[d]) for d in D],
        columns=["dist_code", "demand", "buffer", "received", "holding_cost"],
    )
    shipped = flows.groupby("manufacturer")["doses"].sum()
    mfr_util = pd.DataFrame({"manufacturer": M})
    mfr_util["shipped"] = mfr_util["manufacturer"].map(shipped).fillna(0.0)
    mfr_util["capacity"] = mfr_util["manufacturer"].map(cap)
    mfr_util["utilization"] = mfr_util["shipped"] / mfr_util["capacity"]

    transport_cost = float(flows["transport_cost"].sum())
    status = "OPTIMAL" if model.Status == GRB.OPTIMAL else f"STATUS_{model.Status}"
    return FlowSolution(
        flows=flows,
        dvs_summary=dvs_summary,
        mfr_util=mfr_util,
        transport_cost=transport_cost,
        holding_cost=float(holding_cost),
        total_cost=float(transport_cost + holding_cost),
        status=status,
    )
