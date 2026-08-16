"""vaxdist -- optimizing vaccine distribution over a real Indian cold-chain network.

Two-stage MILP solved with Gurobi:
  Stage 1  select P District Vaccine Stores (DVS) from candidate districts by a
           capacitated p-median that minimizes child-population-weighted travel
           distance to sub-district demand points (proxy for PHC catchments).
  Stage 2  minimize manufacturer -> chosen-DVS transport + holding cost
           (a transportation problem with buffer inventory).
"""

__version__ = "0.1.0"
