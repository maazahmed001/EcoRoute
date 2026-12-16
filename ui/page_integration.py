"""Streamlit Dashboard Page 3: EV Power Physics & Numerical Integration (Labs 9-10).

Implements SRS FR-13.2 (Page 3), FR-06, FR-07, and NFR-07:
- Component-wise EV power breakdown chart (aero, rolling, grade, inertia, regen, AC, net).
- Shaded-area numerical integration view for Distance (km) and Net Battery Energy (kWh).
- 4-method comparison table: Trapezoidal, Simpson's 1/3, Simpson's 3/8 (with composite
  fallback badges), and Unequal-Segment Trapezoidal directly on raw irregular logs.
- Styled with EcoRoute's Volt Paper & Graphite Telemetry design system.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from ecoroute_core.integration import compare_integration_methods
from physics.ev_model import EVProfile, PowerBreakdown, RuntimeModifiers, compute_power_profile
from ui.design_system import (
    DESIGN_TOKENS,
    apply_ecoroute_figure_theme,
    render_chart_caption,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_status_banner,
)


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

    render_page_header(
        title="EV Power Physics & Numerical Integration",
        subtitle=(
            f"Vehicle profile: {profile.name} ({profile.battery_capacity_kwh:.1f} kWh usable, "
            f"{profile.mass_kg:.0f} kg curb mass). Decompose longitudinal traction forces and integrate distance and energy."
        ),
        lab_code="Labs 9–10",
    )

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

    # Symmetrical KPI Strips (4-up desktop, 2x2 hairline mobile)
    render_kpi_strip(
        [
            {"label": "Total Distance (S1/3)", "value": f"{pm['distance_km']:.3f} km", "sub": "uniform grid integral", "tone": "cobalt"},
            {"label": "Net Battery Energy", "value": f"{pm['net_energy_kwh']:.4f} kWh", "sub": f"gross {pm['gross_energy_kwh']:.4f} kWh", "tone": "volt"},
            {"label": "Regen Recovered", "value": f"{pm['regen_energy_kwh']:.4f} kWh", "sub": f"{pm['braking_recovery_pct']:.1f}% braking recovery", "tone": "primary"},
            {"label": "Average Efficiency", "value": f"{pm['wh_per_km']:.1f} Wh/km", "sub": f"AC load {power.effective_ac_kw:.2f} kW", "tone": "primary"},
        ]
    )

    render_kpi_strip(
        [
            {"label": "Peak Traction Draw", "value": f"{pm['peak_traction_kw']:.2f} kW", "sub": "net battery discharge"},
            {"label": "Peak Regen Capture", "value": f"{pm['peak_regen_kw']:.2f} kW", "sub": "battery recharge spike"},
            {"label": "Effective Mass", "value": f"{power.effective_mass_kg:.0f} kg", "sub": "curb + live payload"},
            {"label": "Auxiliary / AC Load", "value": f"{power.effective_ac_kw:.2f} kW", "sub": "continuous cabin draw"},
        ]
    )

    # 1. Component EV Power Breakdown Chart
    render_section_heading("1. Component-Wise EV Longitudinal Power Breakdown")
    fig_power = go.Figure()
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_aero_kw,
            mode="lines",
            name="Aerodynamic Drag (kW)",
            stackgroup="pos_components",
            line=dict(color=DESIGN_TOKENS["cobalt"], width=1.2),
            fillcolor="rgba(29, 78, 216, 0.22)",
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_roll_kw,
            mode="lines",
            name="Rolling Resistance (kW)",
            stackgroup="pos_components",
            line=dict(color=DESIGN_TOKENS["volt"], width=1.2),
            fillcolor="rgba(181, 71, 8, 0.22)",
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_ac_kw,
            mode="lines",
            name="Auxiliary / AC Load (kW)",
            stackgroup="pos_components",
            line=dict(color="#4338CA", width=1.2),
            fillcolor="rgba(67, 56, 202, 0.18)",
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_inertia_kw,
            mode="lines",
            name="Inertial Power m·a·v (kW)",
            line=dict(color=DESIGN_TOKENS["primary"], width=1.7, dash="dot"),
        )
    )
    fig_power.add_trace(
        go.Scatter(
            x=power.t,
            y=power.p_batt_kw,
            mode="lines",
            name="Net Battery Electrical Power (kW)",
            line=dict(color=DESIGN_TOKENS["text"], width=2.4),
        )
    )
    fig_power.add_hline(y=0.0, line_color=DESIGN_TOKENS["border_strong"], opacity=0.55)
    apply_ecoroute_figure_theme(
        fig_power,
        height=420,
        xaxis_title="Time (s)",
        yaxis_title="Power (kW)",
    )
    st.plotly_chart(fig_power, width="stretch")
    render_chart_caption(
        f"Figure 3.1: Stacked aerodynamic, rolling, and AC loads overlaid with inertial power and net electrical "
        f"battery demand (peak draw {pm['peak_traction_kw']:.1f} kW, peak regen {pm['peak_regen_kw']:.1f} kW)."
    )

    # 2. Shaded Area Numerical Integration Plot
    render_section_heading("2. Shaded-Area Integration Visualizer (Distance & Energy)")
    integrand_choice = st.radio(
        "Select Integrand to Shade",
        options=["Battery Electrical Power P(t) for Net Energy (kWh)", "Vehicle Speed v(t) for Total Distance (km)"],
        horizontal=True,
        key="integration_integrand_radio",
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
                line=dict(color=DESIGN_TOKENS["volt"], width=1.9),
                fillcolor="rgba(181, 71, 8, 0.22)",
            )
        )
        fig_area.add_trace(
            go.Scatter(
                x=power.t,
                y=neg_power,
                mode="lines",
                fill="tozeroy",
                name="Regenerative Energy Capture (-kW)",
                line=dict(color=DESIGN_TOKENS["primary"], width=1.9),
                fillcolor="rgba(11, 107, 80, 0.28)",
            )
        )
        y_title = "Net Battery Power (kW)"
        fig_desc = (
            f"Figure 3.2: Shaded positive traction energy draw vs. negative regenerative capture integrating "
            f"to {pm['net_energy_kwh']:.4f} kWh net."
        )
    else:
        fig_area.add_trace(
            go.Scatter(
                x=power.t,
                y=power.speed_kmh,
                mode="lines",
                fill="tozeroy",
                name="Uniform Speed v(t) (km/h)",
                line=dict(color=DESIGN_TOKENS["cobalt"], width=2.2),
                fillcolor="rgba(29, 78, 216, 0.18)",
            )
        )
        y_title = "Speed (km/h)"
        fig_desc = f"Figure 3.2: Shaded speed-time curve integrating to {pm['distance_km']:.3f} km total trip distance."

    apply_ecoroute_figure_theme(
        fig_area,
        height=360,
        xaxis_title="Time (s)",
        yaxis_title=y_title,
    )
    st.plotly_chart(fig_area, width="stretch")
    render_chart_caption(fig_desc)

    # 3. 4-Method Comparison Table (Labs 9 & 10)
    render_section_heading("3. 4-Method Integration Comparison Table (Labs 9–10)")
    fallbacks = [r["label"] for r in ctx["comparison_rows"] if r["fallback_used"]]
    if fallbacks:
        render_status_banner(
            "Composite Tail Rule Applied",
            "Automatic interval-count compatibility fallback used on: " + ", ".join(fallbacks) + ".",
            tone="info",
        )
    st.dataframe(ctx["comparison_df"], width="stretch", hide_index=True)

    render_status_banner(
        "Energy Recovery Verdict",
        (
            f"Across this {pm['distance_km']:.2f} km drive cycle, regenerative braking recovered "
            f"{pm['regen_energy_kwh']:.4f} kWh ({pm['braking_recovery_pct']:.1f}% of available braking energy), "
            f"achieving {pm['wh_per_km']:.1f} Wh/km average consumption."
        ),
        tone="success",
    )
    return ctx
