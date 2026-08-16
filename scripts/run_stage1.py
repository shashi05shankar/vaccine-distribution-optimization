"""Run Stage 1 (DVS selection) on the real MP data and print a summary."""

from __future__ import annotations

from vaxdist import config as C
from vaxdist.data import load_candidate_dvs, load_demand_points
from vaxdist.dvs_select import solve_dvs_selection


def main() -> None:
    demand = load_demand_points()
    cand = load_candidate_dvs()
    sol = solve_dvs_selection(demand, cand, num_dvs=C.NUM_DVS, log=False)

    names = cand.set_index("dist_code")["name"].to_dict()
    print(f"Status: {sol.status} | MIP gap: {sol.mip_gap:.2e}")
    print(f"Objective (dose-kilometres): {sol.weighted_distance:,.0f}")
    print(f"Opened {len(sol.opened)} DVS:")
    dd = sol.dvs_demand.sort_values("assigned_doses", ascending=False)
    for _, r in dd.iterrows():
        print(f"  {names[r.dist_code]:<16} doses={r.assigned_doses:>12,.0f}  points={r.n_points}")
    avg_km = (sol.assignment["dist_km"] * sol.assignment["doses"]).sum() / sol.assignment["doses"].sum()
    print(f"Dose-weighted mean DVS->sub-district distance: {avg_km:.1f} km")


if __name__ == "__main__":
    main()
