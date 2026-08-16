# Optimizing Vaccine Distribution (Gurobi + Streamlit)

A two-stage Mixed-Integer Linear Program over a real Indian vaccine cold-chain network
— **Manufacturers → District Vaccine Stores (DVS) → Primary Health Center catchments** —
that:

1. **selects `P` District Vaccine Stores** from candidate districts with a *capacitated
   p-median* MILP, minimizing child-population-weighted travel distance to sub-district
   demand points; then
2. **routes supply** from real vaccine manufacturers to the chosen DVS with a
   *transportation + holding-cost* MILP,

and visualizes the resulting logistics network on an interactive **Streamlit + Folium** map.

Solved with **Gurobi**. Default study region: **Madhya Pradesh** (config-driven).

> Status: **in development.** Headline numbers below are filled only from an actual solver
> run on real data (project rule: no metric that wasn't computed).

## Data (real vs assumed)

- **Real:** node coordinates (GADM boundary centroids), age 0–6 child population
  (Census 2011), vaccine-manufacturer plant cities, great-circle distances.
- **Assumed (labeled in `src/vaxdist/config.py` and the app sidebar):** doses-per-child
  schedule multiplier, ₹/dose/km transport rate, ₹/dose holding rate, buffer fraction,
  manufacturer capacities.

## Quick start

```bash
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"

python scripts/build_data.py     # download + build real inputs (one time)
python scripts/run_all.py        # solve both stages, write results/results.json
streamlit run app/streamlit_app.py
pytest
```

## Headline results

_To be filled from the real run (Phase 4)._

## Model

See `src/vaxdist/dvs_select.py` (Stage 1 p-median) and `src/vaxdist/flow.py`
(Stage 2 transportation + holding). Requires a Gurobi license (academic WLS works).
