import pandas as pd

from vaxdist.baselines import baseline_dvs_by_demand, greedy_flow_cost, nearest_weighted_distance
from vaxdist.geo import haversine_km


def test_nearest_weighted_distance_picks_closer_dvs():
    demand = pd.DataFrame({
        "sdt_code": [1, 2],
        "latitude": [0.0, 0.0],
        "longitude": [0.0, 10.0],
        "annual_doses": [100, 100],
    })
    dvs = pd.DataFrame({
        "dist_code": [1, 2],
        "latitude": [0.0, 0.0],
        "longitude": [0.0, 10.0],
    })
    # each demand point coincides with a DVS -> mean distance 0
    assert nearest_weighted_distance(demand, dvs, circuity=1.0) == 0.0


def test_baseline_dvs_by_demand_top_k():
    cand = pd.DataFrame({
        "dist_code": [1, 2, 3, 4],
        "district_doses": [10, 40, 30, 20],
    })
    assert baseline_dvs_by_demand(cand, 2) == [2, 3]


def test_greedy_flow_respects_capacity_and_cost():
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
    # largest-first, nearest plant: both DVS equal -> D1 grabs nearest M1 (0 km),
    # D2 must use M2. Cost = rate * km(M2->D2) * 100.
    cost = greedy_flow_cost(mfr, dvs, transport_rate=0.01, buffer_fraction=0.0, circuity=1.0)
    expected = 0.01 * float(haversine_km(0, 10, 0, 2)) * 100.0
    assert abs(cost - expected) < 1e-3
