"""Stage-1 p-median on a tiny fixture whose optimum is obvious by hand."""

import pandas as pd

from vaxdist.dvs_select import solve_dvs_selection


def _line_fixture():
    # Three demand points on a line at lon 0,1,2 (equal demand); candidates coincide.
    demand = pd.DataFrame({
        "sdt_code": [0, 1, 2],
        "latitude": [0.0, 0.0, 0.0],
        "longitude": [0.0, 1.0, 2.0],
        "annual_doses": [100, 100, 100],
    })
    candidates = pd.DataFrame({
        "dist_code": [0, 1, 2],
        "latitude": [0.0, 0.0, 0.0],
        "longitude": [0.0, 1.0, 2.0],
    })
    return demand, candidates


def test_single_median_opens_center():
    demand, cand = _line_fixture()
    # P=1, capacity slack big enough for one facility to serve all three.
    sol = solve_dvs_selection(demand, cand, num_dvs=1, circuity=1.0, capacity_slack=5.0)
    assert sol.status == "OPTIMAL"
    assert sol.opened == [1]                      # the middle point minimises total distance
    assert sol.mip_gap < 1e-6


def test_two_facilities_cover_and_capacity_binds():
    demand, cand = _line_fixture()
    # P=2, cap = 1.5 * 300 / 2 = 225 -> one DVS may hold two of the 100-dose points.
    sol = solve_dvs_selection(demand, cand, num_dvs=2, circuity=1.0, capacity_slack=1.5)
    assert sol.status == "OPTIMAL"
    assert len(sol.opened) == 2
    # every demand point served exactly once
    assert len(sol.assignment) == 3
    assert set(sol.assignment["sdt_code"]) == {0, 1, 2}
    # no opened DVS exceeds capacity cap = 1.5 * 300 / 2 = 225
    loads = sol.assignment.groupby("dist_code")["doses"].sum()
    assert (loads <= 225 + 1e-6).all()
