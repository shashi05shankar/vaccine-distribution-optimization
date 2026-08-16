"""Run Stage 2 (manufacturer -> DVS flow) on the Stage-1 solution and print a summary."""

from __future__ import annotations

from vaxdist import config as C
from vaxdist.data import load_candidate_dvs, load_demand_points, load_manufacturers
from vaxdist.dvs_select import solve_dvs_selection
from vaxdist.flow import solve_flow


def main() -> None:
    demand = load_demand_points()
    cand = load_candidate_dvs()
    mfr = load_manufacturers()

    s1 = solve_dvs_selection(demand, cand, num_dvs=C.NUM_DVS)
    chosen = cand[cand.dist_code.isin(s1.opened)].merge(
        s1.dvs_demand.rename(columns={"assigned_doses": "demand_doses"})[["dist_code", "demand_doses"]],
        on="dist_code",
    )
    s2 = solve_flow(mfr, chosen[["dist_code", "latitude", "longitude", "demand_doses"]])

    print(f"Status: {s2.status}")
    print(f"Transport cost: INR {s2.transport_cost:,.0f}")
    print(f"Holding cost:   INR {s2.holding_cost:,.0f}")
    print(f"Total cost:     INR {s2.total_cost:,.0f}/yr")
    print("\nManufacturer utilization:")
    print(s2.mfr_util.to_string(index=False))


if __name__ == "__main__":
    main()
