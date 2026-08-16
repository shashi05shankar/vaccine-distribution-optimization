"""Stage-2 transportation on a tiny fixture with a hand-checkable optimum."""

import pandas as pd

from vaxdist.geo import haversine_km
from vaxdist.flow import solve_flow


def _fixture():
    # Two DVS; M1 sits on D1, has just enough capacity for D1 only, so D2 must be served
    # by the far M2. Optimum is forced: M1->D1 (free), M2->D2 (costly).
    dvs = pd.DataFrame({
        "dist_code": [1, 2],
        "latitude": [0.0, 0.0],
        "longitude": [0.0, 2.0],
        "demand_doses": [100.0, 100.0],
    })
    mfr = pd.DataFrame({
        "name": ["M1", "M2"],
        "latitude": [0.0, 0.0],
        "longitude": [0.0, 10.0],
        "capacity_doses": [100.0, 200.0],
    })
    return mfr, dvs


def test_capacity_forces_expected_assignment():
    mfr, dvs = _fixture()
    sol = solve_flow(mfr, dvs, transport_rate=0.01, holding_rate=0.0,
                     buffer_fraction=0.0, circuity=1.0)
    assert sol.status == "OPTIMAL"
    served = {(f.manufacturer, f.dist_code): f.doses for f in sol.flows.itertuples()}
    assert abs(served[("M1", 1)] - 100.0) < 1e-6
    assert abs(served[("M2", 2)] - 100.0) < 1e-6
    assert ("M1", 2) not in served                       # M1 is full

    expected_km = float(haversine_km(0, 10, 0, 2))        # M2 -> D2
    assert abs(sol.transport_cost - 0.01 * expected_km * 100.0) < 1e-3
    assert sol.holding_cost == 0.0


def test_buffer_increases_received():
    mfr, dvs = _fixture()
    mfr = mfr.assign(capacity_doses=[200.0, 200.0])       # loosen so buffer fits
    sol = solve_flow(mfr, dvs, transport_rate=0.01, holding_rate=2.0,
                     buffer_fraction=0.25, circuity=1.0)
    assert sol.status == "OPTIMAL"
    # each DVS receives demand*(1+buffer)
    assert abs(sol.dvs_summary["received"].sum() - 2 * 100 * 1.25) < 1e-6
    assert abs(sol.holding_cost - 2.0 * (2 * 100 * 0.25)) < 1e-6
