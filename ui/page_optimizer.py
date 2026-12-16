"""Streamlit Dashboard Page 5: Optimal Eco-Cruising Speed Optimizer (Lab 13).

Implements SRS FR-13.2 (Page 5), FR-10.1 - FR-10.3, and Lab 13 Golden Section Search:
- Minimizes steady-state energy intensity Wh/km and maximizes theoretical full-charge range
  over [v_min, v_max] using from-scratch Golden Section Search.
- Cross-verifies optimal speed symbolically via Lab 3 EVT (SymPy dE/dv = 0).
- Visualizes Golden Ratio interval shrinkage [a_k, b_k] and sensitivity sweeps across
  AC power load (0-4 kW), passenger payload (0-400 kg), and headwind (-20 to +40 km/h).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict

import pandas as pd
import sympy as sp

from ecoroute_core.calculus import extreme_value_theorem
from ecoroute_core.optimization import (
    optimize_eco_cruising_speed,
    sensitivity_sweep_eco_speed,
)
from physics.ev_model import (
    AIR_DENSITY_KG_M3,
    GRAVITY_M_S2,
    EVProfile,
    RuntimeModifiers,
    steady_state_range_km,
    steady_state_wh_per_km,
)
from ui.design_system import (
    DESIGN_TOKENS,
    apply_ecoroute_figure_theme,
    render_chart_caption,
    render_chip_row,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_status_banner,
)


def render_optimizer_page(
    profile: EVProfile,
    modifiers: RuntimeModifiers,
) -> Dict[str, Any]:
    """Render Page 5 (Lab 13: Golden Section Eco-Speed Optimizer) in Streamlit."""
    import plotly.graph_objects as go
    import streamlit as st

    render_page_header(
        title="Optimal Eco-Cruising Speed Optimizer",
        subtitle=(
            f"Vehicle: {profile.name} ({profile.battery_capacity_kwh:.1f} kWh). Find constant speed v* minimizing "
            "steady-state Wh/km and maximizing range via Golden Section Search, cross-checked with SymPy EVT."
        ),
        lab_code="Lab 13",
    )

    with st.expander("Governing Steady-State Objective & Golden Ratio Search (Lab 13)", expanded=False):
        st.latex(
            r"E_{\text{Wh/km}}(v) = \frac{P_{\text{batt,steady}}(v)\cdot 1000}{v_{\text{km/h}}},\qquad "
            r"\text{Range}(v) = \frac{E_{\text{cap}}\cdot 1000}{E_{\text{Wh/km}}(v)},\qquad "
            r"\phi = \frac{1 + \sqrt{5}}{2} \approx 1.618034"
        )

    c1, c2, c3 = st.columns(3)
    with c1:
        v_min = st.number_input("Search Lower Bound v_min (km/h)", 5.0, 80.0, 15.0, 5.0, key="opt_vmin")
    with c2:
        v_max = st.number_input("Search Upper Bound v_max (km/h)", 60.0, 220.0, 160.0, 5.0, key="opt_vmax")
    with c3:
        sweep_axis = st.selectbox(
            "Sensitivity Sweep Parameter",
            options=["ac_load", "payload", "headwind"],
            format_func=lambda s: {
                "ac_load": "AC / Auxiliary Power (0–4 kW)",
                "payload": "Passenger & Cargo Payload (0–450 kg)",
                "headwind": "Headwind / Tailwind (-20 to +40 km/h)",
            }[s],
            key="opt_sweep_axis",
        )

    if v_min >= v_max:
        render_status_banner("Invalid Search Interval", f"v_min ({v_min} km/h) must be strictly less than v_max ({v_max} km/h).", tone="danger")
        return {}

    opt = optimize_eco_cruising_speed(
        wh_per_km_fn=lambda v: steady_state_wh_per_km(profile, v, modifiers=modifiers),
        range_km_fn=lambda v: steady_state_range_km(profile, v, modifiers=modifiers),
        v_min_kmh=float(v_min),
        v_max_kmh=float(v_max),
        tol=1e-5,
    )

    # Symbolic EVT cross-verification (when headwind == 0 & grade == 0)
    v_sym = sp.Symbol("v", positive=True)
    eff_mass = profile.mass_kg + modifiers.payload_kg
    eff_ac = profile.ac_power_kw if modifiers.ac_power_kw is None else modifiers.ac_power_kw
    v_ms_sym = v_sym / sp.Rational(36, 10)
    v_wind_ms = modifiers.headwind_kmh / 3.6
    f_aero_sym = sp.Rational(1, 2) * AIR_DENSITY_KG_M3 * profile.drag_coeff * profile.frontal_area_m2 * (v_ms_sym + v_wind_ms) ** 2
    f_roll_sym = profile.rolling_resistance * eff_mass * GRAVITY_M_S2
    p_batt_kw_sym = ((f_aero_sym + f_roll_sym) * v_ms_sym / 1000.0) / profile.drive_efficiency + eff_ac
    e_wh_km_sym = (p_batt_kw_sym * 1000.0) / v_sym
    sym_evt_diff = None
    if modifiers.grade_pct == 0.0 and modifiers.headwind_kmh >= 0.0:
        evt_check = extreme_value_theorem(e_wh_km_sym, float(v_min), float(v_max), var="v")
        sym_evt_diff = abs(evt_check.min_x - opt["optimal_speed_kmh"])

    chips = [
        (f"Min Wh/km vs Max Range Δv = {opt['speed_agreement_kmh']:.2e} km/h", "success"),
        (f"Converged in {opt['min_wh_result'].iterations} Golden Ratio steps", "info"),
    ]
    if sym_evt_diff is not None:
        chips.append((f"SymPy EVT Cross-Check Δv = {sym_evt_diff:.2e} km/h", "success" if sym_evt_diff < 1e-4 else "warning"))
    render_chip_row(chips)

    render_kpi_strip(
        [
            {"label": "Optimal Cruising Speed v*", "value": f"{opt['optimal_speed_kmh']:.2f} km/h", "sub": f"search [{v_min:.0f}, {v_max:.0f}] km/h", "tone": "primary"},
            {"label": "Minimum Energy Intensity", "value": f"{opt['min_wh_per_km']:.1f} Wh/km", "sub": "steady-state minimum", "tone": "cobalt"},
            {"label": "Maximum Theoretical Range", "value": f"{opt['max_range_km']:.1f} km", "sub": f"100% of {profile.battery_capacity_kwh:.1f} kWh", "tone": "primary"},
            {"label": "Final Bracket Width", "value": f"{opt['min_wh_result'].metadata['final_width']:.2e}", "sub": f"{opt['min_wh_result'].iterations} iterations", "tone": "volt"},
        ]
    )

    # 1. Steady-State Wh/km & Range Curves
    render_section_heading("1. Steady-State Consumption & Range vs. Cruising Speed")
    speeds = [float(v_min) + (float(v_max) - float(v_min)) * i / 140.0 for i in range(141)]
    wh_vals = [steady_state_wh_per_km(profile, v, modifiers=modifiers) for v in speeds]
    rng_vals = [steady_state_range_km(profile, v, modifiers=modifiers) for v in speeds]

    col_e, col_r = st.columns(2)
    with col_e:
        fig_e = go.Figure()
        fig_e.add_trace(
            go.Scatter(x=speeds, y=wh_vals, mode="lines", name="Energy Intensity (Wh/km)", line=dict(color=DESIGN_TOKENS["volt"], width=2.4))
        )
        fig_e.add_trace(
            go.Scatter(
                x=[opt["optimal_speed_kmh"]],
                y=[opt["min_wh_per_km"]],
                mode="markers+text",
                name="Optimal v*",
                text=[f"v* = {opt['optimal_speed_kmh']:.1f} km/h ({opt['min_wh_per_km']:.1f} Wh/km)"],
                textposition="top center",
                marker=dict(color=DESIGN_TOKENS["primary"], size=11, symbol="diamond"),
            )
        )
        apply_ecoroute_figure_theme(fig_e, height=360, xaxis_title="Constant Speed (km/h)", yaxis_title="Consumption (Wh/km)")
        st.plotly_chart(fig_e, width="stretch")
        render_chart_caption("Figure 5.1: Trade-off between low-speed AC overhead (1/v) and high-speed aerodynamic drag (v²).")

    with col_r:
        fig_r = go.Figure()
        fig_r.add_trace(
            go.Scatter(x=speeds, y=rng_vals, mode="lines", name="Theoretical Range (km)", line=dict(color=DESIGN_TOKENS["primary"], width=2.4))
        )
        fig_r.add_trace(
            go.Scatter(
                x=[opt["optimal_speed_kmh"]],
                y=[opt["max_range_km"]],
                mode="markers+text",
                name="Max Range",
                text=[f"{opt['max_range_km']:.1f} km @ {opt['optimal_speed_kmh']:.1f} km/h"],
                textposition="bottom center",
                marker=dict(color=DESIGN_TOKENS["cobalt"], size=11, symbol="circle"),
            )
        )
        apply_ecoroute_figure_theme(fig_r, height=360, xaxis_title="Constant Speed (km/h)", yaxis_title="Full-Battery Range (km)")
        st.plotly_chart(fig_r, width="stretch")
        render_chart_caption("Figure 5.2: Corresponding full-battery cruising range peaking at the exact Golden Section speed v*.")

    # 2. Sensitivity Sweep & Interval Shrinkage
    render_section_heading("2. Sensitivity Sweep & Golden Ratio Interval Shrinkage")
    col_sw, col_sh = st.columns(2)
    with col_sw:
        if sweep_axis == "ac_load":
            p_vals = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
            sweep = sensitivity_sweep_eco_speed(
                lambda v, ac: steady_state_wh_per_km(profile, v, modifiers=replace(modifiers, ac_power_kw=ac)),
                p_vals,
                v_min_kmh=float(v_min),
                v_max_kmh=float(v_max),
                battery_capacity_kwh=profile.battery_capacity_kwh,
            )
            x_label = "AC / Auxiliary Power (kW)"
        elif sweep_axis == "payload":
            p_vals = [0.0, 75.0, 150.0, 225.0, 300.0, 375.0, 450.0]
            sweep = sensitivity_sweep_eco_speed(
                lambda v, pl: steady_state_wh_per_km(profile, v, modifiers=replace(modifiers, payload_kg=pl)),
                p_vals,
                v_min_kmh=float(v_min),
                v_max_kmh=float(v_max),
                battery_capacity_kwh=profile.battery_capacity_kwh,
            )
            x_label = "Payload Mass (kg)"
        else:
            p_vals = [-20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 40.0]
            sweep = sensitivity_sweep_eco_speed(
                lambda v, hw: steady_state_wh_per_km(profile, v, modifiers=replace(modifiers, headwind_kmh=hw)),
                p_vals,
                v_min_kmh=float(v_min),
                v_max_kmh=float(v_max),
                battery_capacity_kwh=profile.battery_capacity_kwh,
            )
            x_label = "Headwind (+ opposing / - tailwind, km/h)"

        fig_sw = go.Figure()
        fig_sw.add_trace(
            go.Scatter(
                x=[r["param_value"] for r in sweep],
                y=[r["optimal_speed_kmh"] for r in sweep],
                mode="lines+markers",
                name="Optimal Speed v* (km/h)",
                line=dict(color=DESIGN_TOKENS["cobalt"], width=2.2),
            )
        )
        apply_ecoroute_figure_theme(fig_sw, height=340, xaxis_title=x_label, yaxis_title="Optimal Speed v* (km/h)")
        st.plotly_chart(fig_sw, width="stretch")
        render_chart_caption("Figure 5.3: Shift in optimal cruising speed v* as environmental and cabin loads vary.")

    with col_sh:
        hist = opt["min_wh_result"].history
        fig_sh = go.Figure()
        fig_sh.add_trace(
            go.Scatter(
                x=[h["k"] for h in hist],
                y=[h["width"] for h in hist],
                mode="lines+markers",
                name="Bracket Width |b_k - a_k|",
                line=dict(color=DESIGN_TOKENS["primary"], width=2.2),
                marker=dict(size=5),
            )
        )
        apply_ecoroute_figure_theme(fig_sh, height=340, xaxis_title="Iteration k", yaxis_title="Bracket Width (km/h, log)", legend_top=False)
        fig_sh.update_yaxes(type="log")
        st.plotly_chart(fig_sh, width="stretch")
        render_chart_caption("Figure 5.4: Exact geometric bracket contraction by factor 1/φ ≈ 0.618 per Golden Section iteration.")

    with st.expander("View Golden Section Iteration Table", expanded=False):
        st.dataframe(pd.DataFrame(opt["min_wh_result"].history), width="stretch", hide_index=True)

    return opt
