"""Streamlit Dashboard Page 5: Optimal Eco-Cruising Speed Optimizer (Lab 13).

Implements SRS FR-10.1 - FR-10.3, FR-13.2 (Page 5), and Ticket #42:
- Derivative-free Golden Section Search finding optimal constant cruising speed v*
  minimizing steady-state Wh/km and maximizing EV range.
- Symbolic Extreme Value Theorem (EVT) cross-verification via SymPy.
- Interactive Wh/km vs. Speed and Max Range vs. Speed Plotly charts with v* markers.
- Golden Ratio bracket-shrinking iteration table & log-scale interval decay chart.
- Multi-tab Sensitivity Sweeps (AC Load, Headwind, Passenger Payload).
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ecoroute_core.optimization import (
    build_speed_efficiency_curve,
    find_optimal_cruising_speed,
    sweep_ac_sensitivity,
    sweep_headwind_sensitivity,
    sweep_payload_sensitivity,
)
from services.pipeline import SimulationReport


def render_optimizer_page(report: SimulationReport) -> Dict[str, Any]:
    """Render Page 5 (Lab 13 Golden Section Search Eco-Speed Optimizer) in Streamlit."""
    st.header("Optimal Eco-Cruising Speed Optimizer (Lab 13 — Golden Section Search)")
    st.caption(
        f"Vehicle: **{report.profile.name}** ({report.profile.battery_capacity_kwh:.1f} kWh) | "
        f"AC Load: **{report.power.effective_ac_kw:.2f} kW** | "
        f"Headwind: **{report.modifiers.headwind_kmh:+.0f} km/h** | "
        f"Effective Mass: **{report.power.effective_mass_kg:.0f} kg**"
    )

    with st.expander("Governing Steady-State Objective & Golden Section Formulas (Lab 13)", expanded=False):
        st.latex(
            r"E_{\text{Wh/km}}(v) = \frac{P_{\text{aero}}(v) + P_{\text{roll}}(v) + P_{\text{grade}}(v)}{\eta_{\text{drive}}\cdot v}"
            r" + \frac{P_{\text{AC}}}{v}, \qquad \text{Range}(v) = \frac{E_{\text{cap}}\cdot 1000}{E_{\text{Wh/km}}(v)}"
        )
        st.latex(
            r"\phi = \frac{1+\sqrt{5}}{2} \approx 1.618034, \qquad "
            r"x_1 = b - \frac{b-a}{\phi}, \qquad x_2 = a + \frac{b-a}{\phi}"
        )

    c1, c2, c3 = st.columns(3)
    with c1:
        v_min = st.number_input("Min Speed Bound v_min (km/h)", min_value=5.0, max_value=80.0, value=15.0, step=5.0)
    with c2:
        v_max = st.number_input("Max Speed Bound v_max (km/h)", min_value=40.0, max_value=220.0, value=160.0, step=10.0)
    with c3:
        tol_label = st.selectbox("Convergence Tolerance", options=["1e-3", "1e-4", "1e-5", "1e-6"], index=2)
        tol = float(tol_label)

    if v_min >= v_max:
        st.error("Lower speed bound `v_min` must be strictly less than upper speed bound `v_max`.")
        return {}

    opt = find_optimal_cruising_speed(
        profile=report.profile,
        v_min_kmh=float(v_min),
        v_max_kmh=float(v_max),
        tol=tol,
        modifiers=report.modifiers,
        verify_with_evt=True,
    )
    min_res = opt["min_wh_result"]
    evt = opt["evt_verification"]

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Optimal Cruising Speed v*", f"{opt['optimal_speed_kmh']:.2f} km/h", delta=f"{min_res.iterations} iterations")
    k2.metric("Minimum Consumption", f"{opt['min_wh_per_km']:.2f} Wh/km", delta=f"{opt['optimal_power_kw']:.2f} kW draw")
    k3.metric("Max Full-Battery Range", f"{opt['max_range_km']:.1f} km")
    if evt is not None and opt["abs_diff_vs_evt_kmh"] is not None:
        k4.metric(
            "SymPy EVT Cross-Check |Δv*|",
            f"{opt['abs_diff_vs_evt_kmh']:.2e} km/h",
            delta=f"EVT: {evt['evt_optimal_speed_kmh']:.2f} km/h",
        )

    # 1. Wh/km vs Speed AND Max Range vs Speed Plots
    curve_df = pd.DataFrame(
        build_speed_efficiency_curve(
            profile=report.profile,
            v_min_kmh=float(v_min),
            v_max_kmh=float(v_max),
            num_points=120,
            modifiers=report.modifiers,
        )
    )

    p1, p2 = st.columns(2)
    with p1:
        st.subheader("1. Energy Intensity (Wh/km) vs. Speed")
        fig_wh = go.Figure()
        fig_wh.add_trace(
            go.Scatter(
                x=curve_df["speed_kmh"],
                y=curve_df["wh_per_km"],
                mode="lines",
                name="Steady-State Wh/km",
                line=dict(color="#1F77B4", width=2.5),
            )
        )
        fig_wh.add_trace(
            go.Scatter(
                x=[opt["optimal_speed_kmh"]],
                y=[opt["min_wh_per_km"]],
                mode="markers",
                name=f"Optimal v* = {opt['optimal_speed_kmh']:.2f} km/h",
                marker=dict(color="#EF553B", size=13, symbol="star"),
            )
        )
        fig_wh.add_vline(x=opt["optimal_speed_kmh"], line_dash="dash", line_color="#EF553B", opacity=0.6)
        fig_wh.update_layout(
            xaxis_title="Constant Cruising Speed (km/h)",
            yaxis_title="Consumption (Wh/km)",
            height=360,
            hovermode="x unified",
        )
        st.plotly_chart(fig_wh, width="stretch")

    with p2:
        st.subheader("2. Maximum Full-Battery Range vs. Speed")
        fig_rng = go.Figure()
        fig_rng.add_trace(
            go.Scatter(
                x=curve_df["speed_kmh"],
                y=curve_df["range_km"],
                mode="lines",
                name="Estimated Range (km)",
                line=dict(color="#00CC96", width=2.5),
                fill="tozeroy",
                fillcolor="rgba(0, 204, 150, 0.12)",
            )
        )
        fig_rng.add_trace(
            go.Scatter(
                x=[opt["optimal_speed_kmh"]],
                y=[opt["max_range_km"]],
                mode="markers",
                name=f"Max Range = {opt['max_range_km']:.1f} km",
                marker=dict(color="#FF7F0E", size=13, symbol="star"),
            )
        )
        fig_rng.add_vline(x=opt["optimal_speed_kmh"], line_dash="dash", line_color="#FF7F0E", opacity=0.6)
        fig_rng.update_layout(
            xaxis_title="Constant Cruising Speed (km/h)",
            yaxis_title="Cruising Range (km)",
            height=360,
            hovermode="x unified",
        )
        st.plotly_chart(fig_rng, width="stretch")

    # 3. Golden Ratio Bracket-Shrinking History
    st.subheader("3. Golden Section Bracket-Shrinking Convergence")
    hist_df = pd.DataFrame(min_res.history)
    b1, b2 = st.columns([1.2, 1.0])
    with b1:
        fig_b = go.Figure()
        fig_b.add_trace(
            go.Scatter(
                x=hist_df["iter"],
                y=hist_df["width"],
                mode="lines+markers",
                name="Bracket Width |b - a|",
                line=dict(color="#636EFA", width=2.2),
            )
        )
        fig_b.update_layout(
            xaxis_title="Iteration k",
            yaxis_title="Bracket Width (km/h, log scale)",
            yaxis_type="log",
            height=300,
        )
        st.plotly_chart(fig_b, width="stretch")
    with b2:
        display_hist = hist_df.rename(
            columns={
                "iter": "Iter",
                "a": "a (km/h)",
                "b": "b (km/h)",
                "x1": "x1",
                "x2": "x2",
                "f_x1": "E(x1)",
                "f_x2": "E(x2)",
                "width": "Width",
            }
        )
        display_hist["Iter"] = display_hist["Iter"].astype(int)
        st.dataframe(display_hist.round(4), width="stretch", height=300, hide_index=True)

    # 4. Multi-Parameter Sensitivity Sweeps (Ticket #34)
    st.divider()
    st.subheader("4. Eco-Speed Sensitivity Analysis (AC Load, Headwind & Payload)")
    t_ac, t_wind, t_mass = st.tabs(["AC / Auxiliary Load (0–4 kW)", "Headwind (0–40 km/h)", "Passenger Payload (0–400 kg)"])

    with t_ac:
        ac_df = pd.DataFrame(
            sweep_ac_sensitivity(report.profile, v_min_kmh=float(v_min), v_max_kmh=float(v_max), base_modifiers=report.modifiers)
        )
        st.caption(
            "Higher constant AC load penalizes slow speeds (more hours spent running HVAC per km), "
            "pushing the optimal cruising speed v* **upward** while lowering total achievable range."
        )
        fig_ac = go.Figure()
        fig_ac.add_trace(go.Scatter(x=ac_df["ac_power_kw"], y=ac_df["optimal_speed_kmh"], mode="lines+markers", name="Optimal Speed v* (km/h)", line=dict(color="#EF553B", width=2.4)))
        fig_ac.update_layout(xaxis_title="AC Load (kW)", yaxis_title="Optimal Speed v* (km/h)", height=280)
        st.plotly_chart(fig_ac, width="stretch")
        st.dataframe(ac_df.round(2), width="stretch", hide_index=True)

    with t_wind:
        wind_df = pd.DataFrame(
            sweep_headwind_sensitivity(report.profile, v_min_kmh=float(v_min), v_max_kmh=float(v_max), base_modifiers=report.modifiers)
        )
        fig_w = go.Figure()
        fig_w.add_trace(go.Scatter(x=wind_df["headwind_kmh"], y=wind_df["max_range_km"], mode="lines+markers", name="Max Range (km)", line=dict(color="#1F77B4", width=2.4)))
        fig_w.update_layout(xaxis_title="Headwind (km/h)", yaxis_title="Max Range at v* (km)", height=280)
        st.plotly_chart(fig_w, width="stretch")
        st.dataframe(wind_df.round(2), width="stretch", hide_index=True)

    with t_mass:
        mass_df = pd.DataFrame(
            sweep_payload_sensitivity(report.profile, v_min_kmh=float(v_min), v_max_kmh=float(v_max), base_modifiers=report.modifiers)
        )
        fig_m = go.Figure()
        fig_m.add_trace(go.Scatter(x=mass_df["payload_kg"], y=mass_df["max_range_km"], mode="lines+markers", name="Max Range (km)", line=dict(color="#00CC96", width=2.4)))
        fig_m.update_layout(xaxis_title="Added Payload (kg)", yaxis_title="Max Range at v* (km)", height=280)
        st.plotly_chart(fig_m, width="stretch")
        st.dataframe(mass_df.round(2), width="stretch", hide_index=True)

    return opt
