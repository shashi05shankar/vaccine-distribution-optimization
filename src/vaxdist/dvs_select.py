"""Stage 1 -- select P District Vaccine Stores (capacitated p-median MILP, Gurobi).

Formulation
-----------
Sets:
    I = sub-district demand points     J = candidate districts (potential DVS)

Parameters:
    w_i   = annual vaccine doses demanded at i (real child pop x dose multiplier)
    d_ji  = road distance (km) from candidate DVS j to demand point i
    cap_j = throughput cap of a DVS = slack * (sum_i w_i) / P
    P     = number of DVS to open

Decision variables:
    y_j in {0,1}   open candidate j as a DVS
    x_ji in {0,1}  demand point i is served by DVS j (single-sourcing)

Objective:  min  sum_j sum_i w_i * d_ji * x_ji     (dose-weighted travel distance)

Constraints:
    sum_j x_ji = 1              for all i     (every demand point served once)
    x_ji <= y_j                for all j,i   (serve only from an opened DVS)
    sum_j y_j = P                            (open exactly P)
    sum_i w_i * x_ji <= cap_j * y_j   for all j  (capacity, only if opened)

This is the classical capacitated p-median (Daskin, "Network and Discrete Location").
The dose-weighting makes the objective the total dose-kilometres a district's cold chain
must travel from its store to the sub-district catchments -- the quantity the senior's
project minimised when "selecting 12 DVS by minimizing travel distances".
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from vaxdist import config as C
from vaxdist.geo import distance_matrix


@dataclass
class DVSSolution:
    opened: list[int]                 # dist_code of each opened DVS
    assignment: pd.DataFrame          # sdt_code, dist_code (serving DVS), dist_km, doses
    dvs_demand: pd.DataFrame          # dist_code, assigned_doses, n_points
    weighted_distance: float          # objective: sum doses*km  (dose-kilometres)
    mip_gap: float
    status: str


def solve_dvs_selection(
    demand: pd.DataFrame,
    candidates: pd.DataFrame,
    *,
    num_dvs: int = C.NUM_DVS,
    circuity: float = C.ROAD_CIRCUITY_FACTOR,
    capacity_slack: float = C.DVS_CAPACITY_SLACK,
    time_limit_s: float = 120.0,
    log: bool = False,
) -> DVSSolution:
    import gurobipy as gp
    from gurobipy import GRB

    dist = distance_matrix(
        candidates, demand, id_col_o="dist_code", id_col_d="sdt_code", circuity=circuity
    )  # rows=dist_code (J), cols=sdt_code (I)
    J = list(dist.index)
    Idx = list(dist.columns)
    w = demand.set_index("sdt_code")["annual_doses"].to_dict()
    total_w = sum(w.values())
    cap = capacity_slack * total_w / num_dvs

    m = gp.Model("dvs_pmedian")
    m.Params.OutputFlag = 1 if log else 0
    m.Params.TimeLimit = float(time_limit_s)
    m.Params.MIPGap = 1e-4

    y = m.addVars(J, vtype=GRB.BINARY, name="y")
    x = m.addVars(J, Idx, vtype=GRB.BINARY, name="x")

    dmat = {(j, i): float(dist.at[j, i]) for j in J for i in Idx}

    m.setObjective(
        gp.quicksum(w[i] * dmat[(j, i)] * x[j, i] for j in J for i in Idx), GRB.MINIMIZE
    )
    for i in Idx:
        m.addConstr(gp.quicksum(x[j, i] for j in J) == 1, f"assign_{i}")
    for j in J:
        for i in Idx:
            m.addConstr(x[j, i] <= y[j])
    m.addConstr(gp.quicksum(y[j] for j in J) == num_dvs, "p_open")
    for j in J:
        m.addConstr(gp.quicksum(w[i] * x[j, i] for i in Idx) <= cap * y[j], f"cap_{j}")

    m.optimize()
    if m.SolCount == 0:
        raise RuntimeError(f"Stage-1 infeasible or no solution (status {m.Status}).")

    opened = [j for j in J if y[j].X > 0.5]
    rows = []
    for j in J:
        for i in Idx:
            if x[j, i].X > 0.5:
                rows.append((i, j, dmat[(j, i)], w[i]))
    assign = pd.DataFrame(rows, columns=["sdt_code", "dist_code", "dist_km", "doses"])
    dvs_demand = (
        assign.groupby("dist_code")
        .agg(assigned_doses=("doses", "sum"), n_points=("sdt_code", "count"))
        .reset_index()
    )
    status = "OPTIMAL" if m.Status == GRB.OPTIMAL else f"STATUS_{m.Status}"
    return DVSSolution(
        opened=opened,
        assignment=assign,
        dvs_demand=dvs_demand,
        weighted_distance=float(m.ObjVal),
        mip_gap=float(m.MIPGap),
        status=status,
    )
