"""Interactive map + dashboard for the vaccine-distribution optimisation.

Shows the real MP cold-chain network: 342 sub-district demand points, the P District
Vaccine Stores chosen by the Stage-1 p-median, their catchment assignments, and the
Stage-2 manufacturer -> DVS supply flows. Sliders re-solve both Gurobi models live.

Run:  streamlit run app/streamlit_app.py     (needs a Gurobi license for re-optimisation)
"""

from __future__ import annotations

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from vaxdist import config as C
from vaxdist.baselines import baseline_dvs_by_demand, greedy_flow_cost, nearest_weighted_distance
from vaxdist.data import load_candidate_dvs, load_demand_points, load_manufacturers
from vaxdist.dvs_select import solve_dvs_selection
from vaxdist.flow import solve_flow

st.set_page_config(page_title="Vaccine Distribution Optimizer", layout="wide")

PALETTE = [
    "#e6194B", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4",
    "#f032e6", "#bfef45", "#fabed4", "#469990", "#9A6324", "#800000",
]


@st.cache_data
def _base_inputs():
    return load_demand_points(), load_candidate_dvs(), load_manufacturers()


@st.cache_data(show_spinner="Solving Gurobi models…")
def solve_network(num_dvs: int, doses_per_child: float, transport_rate: float,
                  holding_rate: float, buffer_fraction: float):
    demand, cand, mfr = _base_inputs()
    demand = demand.copy()
    demand["annual_doses"] = demand["child_pop"] * doses_per_child

    s1 = solve_dvs_selection(demand, cand, num_dvs=num_dvs)
    chosen = cand[cand.dist_code.isin(s1.opened)].merge(
        s1.dvs_demand.rename(columns={"assigned_doses": "demand_doses"})[["dist_code", "demand_doses"]],
        on="dist_code",
    )
    s2 = solve_flow(mfr, chosen[["dist_code", "latitude", "longitude", "demand_doses"]],
                    transport_rate=transport_rate, holding_rate=holding_rate,
                    buffer_fraction=buffer_fraction)

    # Baselines
    opt_km = nearest_weighted_distance(demand, chosen[["dist_code", "latitude", "longitude"]])
    base_codes = baseline_dvs_by_demand(cand, num_dvs)
    base_km = nearest_weighted_distance(
        demand, cand[cand.dist_code.isin(base_codes)][["dist_code", "latitude", "longitude"]])
    greedy = greedy_flow_cost(mfr, chosen[["dist_code", "latitude", "longitude", "demand_doses"]],
                              transport_rate=transport_rate, buffer_fraction=buffer_fraction)

    return {
        "demand": demand, "cand": cand, "mfr": mfr, "chosen": chosen,
        "assignment": s1.assignment, "flows": s2.flows, "mfr_util": s2.mfr_util,
        "s1_status": s1.status, "s1_gap": s1.mip_gap, "s2_status": s2.status,
        "opt_km": opt_km, "base_km": base_km,
        "dist_improve": (base_km - opt_km) / base_km * 100,
        "transport": s2.transport_cost, "holding": s2.holding_cost, "total": s2.total_cost,
        "greedy": greedy, "flow_improve": (greedy - s2.transport_cost) / greedy * 100,
        "total_doses": float(demand["annual_doses"].sum()),
        "total_children": int(demand["child_pop"].sum()),
    }


def build_map(R: dict, show_assign: bool, show_flows: bool) -> folium.Map:
    demand, cand, mfr, chosen = R["demand"], R["cand"], R["mfr"], R["chosen"]
    color = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(sorted(chosen.dist_code))}
    dvs_ll = cand.set_index("dist_code")[["latitude", "longitude"]].to_dict("index")
    names = cand.set_index("dist_code")["name"].to_dict()
    assign_to = R["assignment"].set_index("sdt_code")["dist_code"].to_dict()

    m = folium.Map(location=[23.5, 78.4], zoom_start=6, tiles="cartodbpositron")

    # Demand points, coloured by serving DVS
    for r in demand.itertuples():
        dvs = assign_to.get(r.sdt_code)
        folium.CircleMarker(
            [r.latitude, r.longitude], radius=3, weight=0,
            fill=True, fill_opacity=0.7,
            fill_color=color.get(dvs, "#888888"),
            tooltip=f"{r.name} — {int(r.child_pop):,} children",
        ).add_to(m)

    # Catchment assignment lines
    if show_assign:
        for sdt, dvs in assign_to.items():
            dp = demand[demand.sdt_code == sdt].iloc[0]
            if dvs in dvs_ll:
                folium.PolyLine(
                    [[dp.latitude, dp.longitude], [dvs_ll[dvs]["latitude"], dvs_ll[dvs]["longitude"]]],
                    color=color.get(dvs, "#888888"), weight=0.6, opacity=0.4,
                ).add_to(m)

    # DVS markers
    for c in chosen.dist_code:
        folium.CircleMarker(
            [dvs_ll[c]["latitude"], dvs_ll[c]["longitude"]], radius=9,
            color="black", weight=2, fill=True, fill_color=color[c], fill_opacity=1.0,
            tooltip=f"DVS: {names[c]}",
        ).add_to(m)

    # Manufacturer markers + flow arcs
    max_flow = R["flows"]["doses"].max() if len(R["flows"]) else 1.0
    for r in mfr.itertuples():
        folium.Marker(
            [r.latitude, r.longitude], tooltip=f"{r.name} ({r.city})",
            icon=folium.Icon(color="darkred", icon="industry", prefix="fa"),
        ).add_to(m)
    if show_flows:
        for f in R["flows"].itertuples():
            src = mfr[mfr.name == f.manufacturer].iloc[0]
            folium.PolyLine(
                [[src.latitude, src.longitude],
                 [dvs_ll[f.dist_code]["latitude"], dvs_ll[f.dist_code]["longitude"]]],
                color="#1f3a93", weight=1 + 6 * (f.doses / max_flow), opacity=0.55,
                tooltip=f"{f.manufacturer} → {names[f.dist_code]}: {f.doses:,.0f} doses",
            ).add_to(m)
    return m


# ---------------------------------------------------------------------------- sidebar
st.sidebar.title("Model settings")
st.sidebar.caption("Real inputs: GADM HQ coords + Census-2011 child population. "
                   "Numbers below are labelled **assumptions**.")
num_dvs = st.sidebar.slider("District Vaccine Stores (P)", 4, 20, C.NUM_DVS)
doses = st.sidebar.slider("Doses per child / year", 5.0, 15.0, C.DOSES_PER_CHILD_PER_YEAR, 0.5)
trate = st.sidebar.slider("Transport ₹/dose/km", 0.005, 0.05, C.TRANSPORT_RATE_INR_PER_DOSE_PER_KM, 0.005)
hrate = st.sidebar.slider("Holding ₹/dose/yr", 0.0, 5.0, C.HOLDING_RATE_INR_PER_DOSE, 0.5)
buf = st.sidebar.slider("Safety-buffer fraction", 0.0, 0.5, C.BUFFER_STOCK_FRACTION, 0.05)
show_assign = st.sidebar.checkbox("Show catchment assignments", value=True)
show_flows = st.sidebar.checkbox("Show manufacturer → DVS flows", value=True)

R = solve_network(num_dvs, doses, trate, hrate, buf)

# ---------------------------------------------------------------------------- header
st.title("Optimizing Vaccine Distribution — Madhya Pradesh")
st.caption("Two-stage MILP (Gurobi): capacitated p-median DVS selection, then "
           "manufacturer→DVS transportation + holding. Real Census-2011 demand.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Children 0–6 (real)", f"{R['total_children']:,}")
c2.metric("Annual doses", f"{R['total_doses']/1e6:,.1f} M")
c3.metric("Dose-weighted mean distance",
          f"{R['opt_km']:.1f} km", f"-{R['dist_improve']:.1f}% vs naive", delta_color="inverse")
c4.metric("Total annual cost",
          f"₹{R['total']/1e9:,.2f} B", f"-{R['flow_improve']:.1f}% transport vs greedy",
          delta_color="inverse")

st.markdown(
    f"**Stage 1** {R['s1_status']} (gap {R['s1_gap']:.0e}) · "
    f"**Stage 2** {R['s2_status']} · "
    f"Transport ₹{R['transport']/1e9:.2f} B + Holding ₹{R['holding']/1e6:.1f} M · "
    f"naive {R['base_km']:.1f} km → optimal {R['opt_km']:.1f} km"
)

left, right = st.columns([3, 2])
with left:
    st_folium(build_map(R, show_assign, show_flows), height=560, use_container_width=True)
with right:
    st.subheader("Chosen DVS & load")
    tbl = R["chosen"][["name", "demand_doses"]].sort_values("demand_doses", ascending=False)
    tbl["demand_doses"] = tbl["demand_doses"].map(lambda v: f"{v:,.0f}")
    st.dataframe(tbl.rename(columns={"name": "DVS", "demand_doses": "annual doses"}),
                 hide_index=True, use_container_width=True, height=250)
    st.subheader("Manufacturer utilization")
    mu = R["mfr_util"].copy()
    mu["utilization"] = (mu["utilization"] * 100).map(lambda v: f"{v:.0f}%")
    st.dataframe(mu[["manufacturer", "utilization"]], hide_index=True,
                 use_container_width=True, height=250)
