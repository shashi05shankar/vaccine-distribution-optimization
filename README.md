# Optimizing Vaccine Distribution (Gurobi + Streamlit)

A two-stage Mixed-Integer Linear Program over a **real** Madhya Pradesh vaccine cold-chain
network — **Manufacturers → District Vaccine Stores (DVS) → sub-district (PHC) catchments** —
that:

1. **selects `P` District Vaccine Stores** from the state's districts with a *capacitated
   p-median* MILP, minimizing child-population-weighted travel distance to 342 sub-district
   demand points; then
2. **routes supply** from 7 real vaccine manufacturers to the chosen DVS with a *capacitated
   transportation + holding-cost* MILP,

and visualizes the resulting logistics network on an interactive **Streamlit + Folium** map.

Solved with **Gurobi** (academic WLS license). Study region **Madhya Pradesh**; the pipeline
is config-driven (`STATE` in `src/vaxdist/config.py`) so it re-targets any Indian state.

## Headline results (real Gurobi run — `results/results.json`)

Real inputs: **342 sub-districts**, **52 candidate districts → 12 DVS**, **7 manufacturers**;
**10,809,395 children aged 0–6** (Census 2011) → **118.9 M doses/yr** at 11 doses/child.

| Stage | Result |
|---|---|
| **1 — DVS selection** | **OPTIMAL** (MIP gap 0). Dose-weighted mean store→catchment distance **80.3 km** (naive: stores in the 12 largest districts) **→ 72.6 km optimal = 9.7% shorter**. |
| **2 — Supply flow** | **OPTIMAL**. Transport **₹2.03 B** + holding **₹44.6 M** = **₹2.07 B/yr**. Nearest-plant greedy transport ₹2.20 B **→ optimal = 8.1% cheaper**. |

Chosen 12 DVS: Rewa, Jabalpur, Bhopal, Indore, Gwalior, Ratlam, Guna, Chhindwara, Barwani,
Sagar, Chhatarpur, Khandwa. Manufacturer utilization: Serum (Pune) 90%; Bharat Biotech,
Biological E, Zydus, Panacea, BIBCOL at capacity; Indian Immunologicals 28%.

## Data (real vs assumed)

- **Real:** sub-district & district **headquarter coordinates** (datta07/INDIAN-SHAPEFILES,
  carrying Census-2011 codes); **age 0–6 child population** per sub-district (Census 2011
  Primary Census Abstract, `P_06`); **manufacturer plant cities**; great-circle distances.
  The population↔coordinate join is exact on the Census sub-district code (100% of 342 points).
- **Assumed (labeled in `src/vaxdist/config.py` and the app sidebar):** doses-per-child
  multiplier (11), transport ₹0.02/dose/km, holding ₹1.5/dose/yr, 25% safety buffer, 1.2 road
  circuity, DVS capacity slack, manufacturer capacity shares. The real quantities they
  multiply are what make the optimization defensible.

Raw files are **not committed** (large, re-downloadable); the small processed parquets **are**,
so the app and tests run offline. See *Reproducing the data* below.

## Quick start

```bash
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"

python scripts/run_all.py                 # solve both stages -> results/results.json
streamlit run app/streamlit_app.py        # interactive map + live re-optimization
pytest                                     # 13 tests (both MILPs on hand-checked fixtures)
```

Re-optimization in the app and `run_all.py` need a Gurobi license (academic WLS works).

## Reproducing the data (`scripts/build_data.py`)

Raw sources live under `data/raw/` (git-ignored):
- **Census PCA** (per-district xlsx with `P_06`): partial sparse clone of `unabombi/census2011`
  — the `PCA/Madhya Pradesh ` folder — extracted via `git show` (the folder has a trailing
  space, illegal as a Windows path).
- **HQ coordinates:** the two `MADHYA PRADESH … Hq.geojson` files from
  `datta07/INDIAN-SHAPEFILES`.

`build_data.py` joins them on the Census sub-district / district codes and writes the three
`data/processed/*.parquet` inputs.

## Models

- `src/vaxdist/dvs_select.py` — Stage 1 capacitated p-median (binary open/assign).
- `src/vaxdist/flow.py` — Stage 2 transportation + safety-stock holding.
- `src/vaxdist/baselines.py` — naive DVS placement & greedy flow, for the % improvements.

## Honest caveats

- The 9.7% distance gain is measured against a *already-sensible* baseline (stores in the 12
  biggest districts); against a worse layout the gain is larger. Reported honestly, not inflated.
- Distances are great-circle × 1.2 circuity, not road-routed — standard at state/strategic scale.
- Stage 2's optimization is the transport assignment; holding cost prices a fixed mandated
  buffer. All ₹ figures inherit the labeled cost assumptions; population and coordinates are real.
