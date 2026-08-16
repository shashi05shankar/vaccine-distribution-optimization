"""End-to-end pipeline: Stage 1 + Stage 2 + baselines -> results/results.json.

Every number written here is computed from an actual Gurobi run on the real MP data.
Assumptions (dose multiplier, cost rates, buffer, capacities) are recorded alongside the
results so nothing on the README/resume is an un-labelled figure.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from vaxdist import config as C
from vaxdist.baselines import baseline_dvs_by_demand, greedy_flow_cost, nearest_weighted_distance
from vaxdist.data import load_candidate_dvs, load_demand_points, load_manufacturers
from vaxdist.dvs_select import solve_dvs_selection
from vaxdist.flow import solve_flow


def main() -> dict:
    demand = load_demand_points()
    cand = load_candidate_dvs()
    mfr = load_manufacturers()
    names = cand.set_index("dist_code")["name"].to_dict()

    # ---- Stage 1: optimal DVS selection ------------------------------------------------
    s1 = solve_dvs_selection(demand, cand, num_dvs=C.NUM_DVS)
    chosen = cand[cand.dist_code.isin(s1.opened)].merge(
        s1.dvs_demand.rename(columns={"assigned_doses": "demand_doses"})[["dist_code", "demand_doses"]],
        on="dist_code",
    )
    opt_nearest_km = nearest_weighted_distance(demand, chosen[["dist_code", "latitude", "longitude"]])

    # ---- Stage 1 baseline: 12 largest-demand districts --------------------------------
    base_codes = baseline_dvs_by_demand(cand, C.NUM_DVS)
    base_coords = cand[cand.dist_code.isin(base_codes)]
    base_nearest_km = nearest_weighted_distance(demand, base_coords[["dist_code", "latitude", "longitude"]])
    dist_improve = (base_nearest_km - opt_nearest_km) / base_nearest_km

    # ---- Stage 2: optimal manufacturer -> DVS flow ------------------------------------
    s2 = solve_flow(mfr, chosen[["dist_code", "latitude", "longitude", "demand_doses"]])
    greedy_cost = greedy_flow_cost(mfr, chosen[["dist_code", "demand_doses"]].assign(
        latitude=chosen["latitude"].values, longitude=chosen["longitude"].values))
    flow_improve = (greedy_cost - s2.transport_cost) / greedy_cost

    total_doses = float(demand["annual_doses"].sum())
    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "state": C.STATE_GADM_NAME_1,
        "inputs": {
            "n_demand_points": int(len(demand)),
            "n_candidate_dvs": int(len(cand)),
            "n_manufacturers": int(len(mfr)),
            "num_dvs_selected": C.NUM_DVS,
            "total_children_0_6": int(demand["child_pop"].sum()),
            "total_annual_doses": total_doses,
        },
        "assumptions": {
            "doses_per_child_per_year": C.DOSES_PER_CHILD_PER_YEAR,
            "transport_rate_inr_per_dose_per_km": C.TRANSPORT_RATE_INR_PER_DOSE_PER_KM,
            "holding_rate_inr_per_dose": C.HOLDING_RATE_INR_PER_DOSE,
            "buffer_stock_fraction": C.BUFFER_STOCK_FRACTION,
            "road_circuity_factor": C.ROAD_CIRCUITY_FACTOR,
            "dvs_capacity_slack": C.DVS_CAPACITY_SLACK,
            "supply_to_demand_ratio": C.SUPPLY_TO_DEMAND_RATIO,
        },
        "stage1_dvs_selection": {
            "status": s1.status,
            "mip_gap": s1.mip_gap,
            "objective_dose_km": s1.weighted_distance,
            "opened_dvs": [names[c] for c in s1.opened],
            "opt_dose_weighted_km": opt_nearest_km,
            "baseline_dose_weighted_km": base_nearest_km,
            "baseline_dvs": [names[c] for c in base_codes],
            "distance_improvement_pct": dist_improve * 100,
        },
        "stage2_flow": {
            "status": s2.status,
            "transport_cost_inr": s2.transport_cost,
            "holding_cost_inr": s2.holding_cost,
            "total_cost_inr": s2.total_cost,
            "greedy_baseline_transport_inr": greedy_cost,
            "transport_improvement_pct": flow_improve * 100,
            "manufacturer_utilization": {
                r.manufacturer: round(r.utilization, 4) for r in s2.mfr_util.itertuples()
            },
        },
    }

    C.RESULTS.mkdir(parents=True, exist_ok=True)
    (C.RESULTS / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Persisted solution tables for the dashboard.
    s1.assignment.to_parquet(C.RESULTS / "assignment.parquet", index=False)
    chosen.to_parquet(C.RESULTS / "chosen_dvs.parquet", index=False)
    s2.flows.to_parquet(C.RESULTS / "flows.parquet", index=False)

    _print_headline(results)
    return results


def _print_headline(r: dict) -> None:
    s1, s2 = r["stage1_dvs_selection"], r["stage2_flow"]
    print("\n===== HEADLINE (real Gurobi run) =====")
    print(f"State: {r['state']} | {r['inputs']['n_demand_points']} sub-districts, "
          f"{r['inputs']['n_candidate_dvs']} candidate districts -> {r['inputs']['num_dvs_selected']} DVS")
    print(f"Real children 0-6: {r['inputs']['total_children_0_6']:,} "
          f"-> {r['inputs']['total_annual_doses']:,.0f} doses/yr (x{r['assumptions']['doses_per_child_per_year']})")
    print(f"Stage 1: {s1['status']} (gap {s1['mip_gap']:.1e}). Dose-weighted mean distance "
          f"{s1['baseline_dose_weighted_km']:.1f} km (naive) -> {s1['opt_dose_weighted_km']:.1f} km "
          f"(optimal) = {s1['distance_improvement_pct']:.1f}% shorter.")
    print(f"Stage 2: {s2['status']}. Transport INR {s2['transport_cost_inr']:,.0f} + holding "
          f"INR {s2['holding_cost_inr']:,.0f} = INR {s2['total_cost_inr']:,.0f}/yr. "
          f"Greedy transport INR {s2['greedy_baseline_transport_inr']:,.0f} -> "
          f"optimal = {s2['transport_improvement_pct']:.1f}% cheaper.")


if __name__ == "__main__":
    main()
