"""Streamlit Dashboard Page 3: EV Power Physics & Numerical Integration (Labs 9-10).

Implements SRS FR-13.2 (Page 3), FR-06, FR-07, and NFR-07:
- Component-wise EV power breakdown chart (aero, rolling, grade, inertia, regen, AC, net).
- Shaded-area numerical integration view for Distance (km) and Net Battery Energy (kWh).
- 4-method comparison table: Trapezoidal, Simpson's 1/3, Simpson's 3/8 (with composite
  fallback badges), and Unequal-Segment Trapezoidal directly on raw irregular logs.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from ecoroute_core.integration import compare_integration_methods
from physics.ev_model import EVProfile, PowerBreakdown, RuntimeModifiers, compute_power_profile


def build_integration_context(
    profile: EVProfile,
    t_uniform: Sequence[float],
    v_uniform_kmh: Sequence[float],
    accel_uniform_ms2: Sequence[float],
    t_raw: Optional[Sequence[float]] = None,
    v_raw_kmh: Optional[Sequence[float]] = None,
    modifiers: Optional[RuntimeModifiers] = None,
) -> Dict[str, Any]:
    """Compute EV power breakdown and 4-method numerical integration benchmark table."""
    power: PowerBreakdown = compute_power_profile(
        profile=profile,
        t=t_uniform,
        speed_kmh=v_uniform_kmh,
        accel_ms2=accel_uniform_ms2,
        modifiers=modifiers,
    )

    comparison_rows = compare_integration_methods(
        t_uniform=power.t,
        speed_uniform_kmh=power.speed_kmh,
        p_batt_uniform_kw=power.p_batt_kw,
        t_raw=t_raw,
        speed_raw_kmh=v_raw_kmh,
        p_regen_uniform_kw=power.p_regen_kw,
    )

    table_records: List[Dict[str, Any]] = []
    for row in comparison_rows:
        table_records.append(
            {
                "Numerical Method": row["label"],
                "Intervals": row["num_intervals"],
                "Distance (km)": round(row["distance_km"], 5),
                "Dist Δ vs S1/3 (%)": round(row["distance_diff_pct"], 4),
                "Gross Energy (kWh)": (
                    None if row["gross_energy_kwh"] is None else round(row["gross_energy_kwh"], 5)
                ),
                "Regen Recovered (kWh)": (
                    None if row["regen_energy_kwh"] is None else round(row["regen_energy_kwh"], 5)
                ),
                "Net Energy (kWh)": (
                    None if row["net_energy_kwh"] is None else round(row["net_energy_kwh"], 5)
                ),
                "Consumption (Wh/km)": (
                    None if row["wh_per_km"] is None else round(row["wh_per_km"], 2)
                ),
                "Composite Rule(s)": " + ".join(row["sub_rules"]),
                "Fallback Applied": "Yes" if row["fallback_used"] else "No",
            }
        )

    simpson_ref = comparison_rows[1]  # Simpson's 1/3 reference
    return {
        "power": power,
        "comparison_rows": comparison_rows,
        "comparison_df": pd.DataFrame(table_records),
        "primary_metrics": {
            "distance_km": simpson_ref["distance_km"],
            "gross_energy_kwh": simpson_ref["gross_energy_kwh"],
            "regen_energy_kwh": simpson_ref["regen_energy_kwh"],
            "net_energy_kwh": simpson_ref["net_energy_kwh"],
            "wh_per_km": simpson_ref["wh_per_km"],
            "peak_traction_kw": power.peak_traction_kw,
            "peak_regen_kw": power.peak_regen_kw,
            "braking_recovery_pct": power.braking_recovery_pct,
        },
    }


def render_integration_page(
    profile: EVProfile,
    t_uniform: Sequence[float],
    v_uniform_kmh: Sequence[float],
    accel_uniform_ms2: Sequence[float],
    t_raw: Optional[Sequence[float]] = None,
    v_raw_kmh: Optional[Sequence[float]] = None,
    modifiers: Optional[RuntimeModifiers] = None,
) -> Dict[str, Any]:
    """Render Page 3 (EV Longitudinal Power & Labs 9-10 Numerical Integration) in Streamlit."""
    import plotly.graph_objects as go
    import streamlit as st

    st.header("EV Power Physics & Numerical Integration (Labs 9–10)")
    st.caption(f"Vehicle Profile: **{profile.name}** ({profile.battery_capacity_kwh:.1f} kWh usable)")

    with st.expander("Governing Physics & Integration Formulas (Labs 9–10)", expanded=False):
        st.latex(
            r"P_{\text{wheel}}(t) = \left(\tfrac{1}{2}\rho C_d A (v + v_{\text{wind}})^2 "
            r"+ C_{rr} m g \cos\theta + m g \sin\theta + m a(t)\right) v(t)"
        )
        st.latex(
            r"\text{Distance (km)} = \frac{1}{3600}\int_{t_0}^{t_n} v_{\text{km/h}}(t)\,dt,"
            r"\qquad E_{\text{net}}\text{ (kWh)} = \frac{1}{3600}\int_{t_0}^{t_n} P_{\text{batt,kW}}(t)\,dt"
        )
        st.latex(
            r"I_{\text{Trap}} = \frac{h}{2}\left[y_0 + 2\sum_{i=1}^{n-1}y_i + y_n\right],"
            r"\quad I_{1/3} = \frac{h}{3}\left[y_0 + 4\sum_{\text{odd}}y_i + 2\sum_{\text{even}}y_i + y_n\right],"
            r"\quad I_{3/8} = \frac{3h}{8}\left[y_0 + 3\sum_{3\nmid i}y_i + 2\sum_{3\mid i}y_i + y_n\right]"
        )

    ctx = build_integration_context(
        profile=profile,
        t_uniform=t_uniform,
        v_uniform_kmh=v_uniform_kmh,
        accel_uniform_ms2=accel_uniform_ms2,
        t_raw=t_raw,
        v_raw_kmh=v_raw_kmh,
        modifiers=modifiers,
    )
    pm = ctx["primary_metrics"]
    power: PowerBreakdown = ctx["power"]

    # KPI Row 1: Distance & Energy
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Distance (S1/3)", f"{pm['distance_km']:.3f} km")
    k2.metric("Net Energy Consumed", f"{pm['net_energy_kwh']:.4f} kWh")
    k3.metric("Regen Energy Recovered", f"{pm['regen_energy_kwh']:.4f} kWh")
    k4.metric("Avg Consumption", f"{pm['wh_per_km']:.1f} Wh/km")

    # KPI Row 2: Power Extremes
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Peak Traction Power", f"{pm['peak_traction_kw']:.2f} kW")
    p2.metric("Peak Regen Power", f"{pm['peak_regen_kw']:.2f} kW")
    p3.metric("Braking Recovery", f"{pm['braking_recovery_pct']:.1f}%")
    p4.metric("Auxiliary / AC Load", f"{power.effective_ac_kw:.2f} kW")

    # 1. Stacked / Component EV Power Breakdown Chart
    st.subheader("1. Component-Wise EV Longitudinal Power Breakdown")
    fig_power = go.Figure()
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_aero_kw,
            mode="lines",
            name="Aerodynamic Drag (kW)",
            stackgroup="pos_components",
            line=dict(color="#3b82f6", width=1),
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_roll_kw,
            mode="lines",
            name="Rolling Resistance (kW)",
            stackgroup="pos_components",
            line=dict(color="#f59e0b", width=1),
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_ac_kw,
            mode="lines",
            name="Auxiliary / AC Load (kW)",
            stackgroup="pos_components",
            line=dict(color="#8b5cf6", width=1),
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_inertia_kw,
            mode="lines",
            name="Inertial Power m·a·v (kW)",
            line=dict(color="#10b981", width=1.6, dash="dot"),
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_batt_kw,
            mode="lines",
            name="Net Battery Electrical Power (kW)",
            line=dict(color="#111827", width=2.4),
        )
    )
    fig_power.add_hline(y=0.0, line_color="#64748b", opacity=0.6)
    fig_power.update_layout(
        xaxis_title="Time (s)",
        yaxis_title="Power (kW)",
        hovermode="x unified",
        template="plotly_white",
        height=420,
    )
    st.plotly_chart(fig_power, use_container_width=True)

    # 2. Shaded Area Numerical Integration Plot
    st.subheader("2. Shaded-Area Integration Visualizer (Distance & Energy)")
    integrand_choice = st.radio(
        "Select Integrand to Shade",
        options=["Battery Electrical Power P(t) → Net Energy (kWh)", "Vehicle Speed v(t) → Total Distance (km)"],
        horizontal=True,
    )

    fig_area = go.Figure()
    if integrand_choice.startswith("Battery"):
        pos_power = [max(0.0, p) for p in power.p_batt_kw]
        neg_power = [min(0.0, p) for p in power.p_batt_kw]
        fig_area.add_trace(
            go.Scatter(
                x=power.t,
                y=pos_power,
                mode="lines",
                fill="tozeroy",
                name="Traction + AC Energy Draw (+kW)",
                line=dict(color="#ef4444", width=1.8),
                fillcolor="rgba(239, 68, 68, 0.25)",
            )
        )
        fig_area.add_trace(
            go.Scatter(
                x=power.t,
                y=neg_power,
                mode="lines",
                fill="tozeroy",
                name="Regenerative Energy Capture (-kW)",
                line=dict(color="#16a34a", width=1.8),
                fillcolor="rgba(22, 163, 74, 0.30)",
            )
        )
        fig_area.update_layout(yaxis_title="Net Battery Power (kW)")
    else:
        fig_area.add_trace(
            go.Scatter(
                x=power.t,
                y=power.speed_kmh,
                mode="lines",
                fill="tozeroy",
                name="Uniform Speed v(t) (km/h)",
                line=dict(color="#0ea5e9", width=2.2),
                fillcolor="rgba(14, 165, 233, 0.22)",
            )
        )
        fig_area.update_layout(yaxis_title="Speed (km/h)")

    fig_area.update_layout(
        xaxis_title="Time (s)",
        hovermode="x unified",
        template="plotly_white",
        height=360,
    )
    st.plotly_chart(fig_area, use_container_width=True)

    # 3. 4-Method Comparison Table (Labs 9 & 10)
    st.subheader("3. 4-Method Integration Comparison Table (Labs 9–10)")
    fallbacks = [r["label"] for r in ctx["comparison_rows"] if r["fallback_used"]]
    if fallbacks:
        st.info(
            "Composite tail fallback applied automatically for interval-count compatibility on: "
            + ", ".join(fallbacks)
            + "."
        )
    st.dataframe(ctx["comparison_df"], use_container_width=True, hide_index=True)

    st.success(
        f"Across the {pm['distance_km']:.2f} km drive cycle, regenerative braking recovered "
        f"{pm['regen_energy_kwh']:.4f} kWh ({pm['braking_recovery_pct']:.1f}% of available braking energy), "
        f"yielding an average efficiency of {pm['wh_per_km']:.1f} Wh/km."
    )
    return ctx
