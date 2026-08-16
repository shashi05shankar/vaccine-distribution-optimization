"""Great-circle (haversine) distance between real coordinates, scaled to approximate
road distance -- the standard proxy for strategic/tactical network design at inter-city
scale (see Daskin, "Network and Discrete Location"). No routable road graph is built:
nodes here span a whole state, where great-circle x circuity is the accepted approximation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance in km. Inputs broadcast like numpy arrays."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def road_km(lat1, lon1, lat2, lon2, circuity: float) -> np.ndarray:
    return haversine_km(lat1, lon1, lat2, lon2) * circuity


def distance_matrix(
    origins: pd.DataFrame,
    dests: pd.DataFrame,
    *,
    id_col_o: str,
    id_col_d: str,
    circuity: float = 1.0,
) -> pd.DataFrame:
    """Road-distance matrix (km); rows indexed by origins[id_col_o], cols by dests[id_col_d].
    Both frames must have 'latitude' and 'longitude' columns."""
    lat_o = origins["latitude"].to_numpy()[:, None]
    lon_o = origins["longitude"].to_numpy()[:, None]
    lat_d = dests["latitude"].to_numpy()[None, :]
    lon_d = dests["longitude"].to_numpy()[None, :]
    d = road_km(lat_o, lon_o, lat_d, lon_d, circuity)
    return pd.DataFrame(d, index=origins[id_col_o].to_numpy(), columns=dests[id_col_d].to_numpy())
