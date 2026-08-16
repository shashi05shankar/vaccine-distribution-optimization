import numpy as np
import pandas as pd

from vaxdist.geo import distance_matrix, haversine_km, road_km


def test_haversine_known_distance():
    # Pune (18.5204, 73.8567) -> Bhopal (23.2599, 77.4126) is ~643 km great-circle.
    d = float(haversine_km(18.5204, 73.8567, 23.2599, 77.4126))
    assert 630 < d < 660


def test_haversine_zero_and_symmetry():
    assert float(haversine_km(20, 78, 20, 78)) == 0.0
    a = float(haversine_km(20, 78, 22, 80))
    b = float(haversine_km(22, 80, 20, 78))
    assert abs(a - b) < 1e-9


def test_road_circuity_scales():
    base = float(haversine_km(20, 78, 22, 80))
    assert abs(float(road_km(20, 78, 22, 80, 1.2)) - 1.2 * base) < 1e-6


def test_distance_matrix_shape_and_values():
    o = pd.DataFrame({"oid": [1, 2], "latitude": [20, 21], "longitude": [78, 79]})
    d = pd.DataFrame({"did": [10, 11, 12], "latitude": [20, 22, 24],
                      "longitude": [78, 80, 82]})
    dm = distance_matrix(o, d, id_col_o="oid", id_col_d="did", circuity=1.0)
    assert dm.shape == (2, 3)
    assert list(dm.index) == [1, 2] and list(dm.columns) == [10, 11, 12]
    assert dm.at[1, 10] == 0.0  # coincident points
