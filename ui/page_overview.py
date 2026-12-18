"""Streamlit Dashboard Page 1: Overview, KPI Banner & Trip Setup (Ticket #40 / FR-13).

Displays:
- Top KPI summary strip (Distance, Net Energy, Efficiency, Final SoC, Remaining Range, Optimal Speed).
- High-level dual-axis Plotly overview of resampled speed profile and RK4 Battery SoC trajectory.
- Active EV profile specifications, irregular CSV gap telemetry, and stage-by-stage timing profile (NFR-01).
"""

from __future__ import annotations

from typing import Dict

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from services.pipeline import SimulationReport


def render_kpi_banner(report: SimulationReport) -> None:
    """Render the persistent top KPI banner summarizing the active simulation run."""
    pi = report.primary_integration
    opt = report.optimization
    final_soc = report.primary_ode.y[-1]
    soc_drop = report.config.initial_soc_pct - final_soc

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(
        "Total Distance",
        f"{pi['distance_km']:.3f} km",
        delta=f"{report.dataset.duration_sec:.0f}s trip",
    )
    k2.metric(
        "Net Energy Used",
        f"{pi['net_energy_kwh']:.4f} kWh",
        delta=f"{pi['wh_per_km']:.1f} Wh/km",
    )
    k3.metric(
        f"Final SoC ({report.primary_ode.method.upper()})",
        f"{final_soc:.2f}%",
        delta=f"-{soc_drop:.2f}%",
        delta_color="inverse",
    )
    if report.projected_remaining_range_km is not None:
        err_km = report.projected_remaining_range_km * (report.propagated_error_pct / 100.0)
        k4.metric(
            "Predicted Remaining Range",
            f"{report.projected_remaining_range_km:.1f} km",
            delta=f"±{err_km:.1f} km ({report.propagated_error_pct:.1f}%)",
        )
    else:
        k4.metric("Predicted Remaining Range", "N/A")

    k5.metric(
        "Optimal Eco-Speed (Lab 13)",
        f"{opt['optimal_speed_kmh']:.1f} km/h",
        delta=f"Max {opt['max_range_km']:.0f} km",
    )


def render_overview_page(report: SimulationReport) -> None:
    """Render Page 1 (Overview, Trip Telemetry & Pipeline Performance)."""
    st.header("EcoRoute — EV Battery & Range Predictor Overview")
    st.caption(
        f"Vehicle: **{report.profile.name}** ({report.profile.battery_capacity_kwh:.1f} kWh) | "
        f"Trip: **{report.dataset.trip_name}** (`{report.dataset.source_filename}`) | "
        f"Full Pipeline Runtime: **{report.elapsed_total_sec * 1000.0:.1f} ms** "
        f"({'PASS < 2.0s NFR-01' if report.elapsed_total_sec < 2.0 else 'SLOW'})"
    )

    # Dual-axis overview chart: Speed (km/h) & Battery SoC (%)
    st.subheader("1. Trip Speed Profile & Simulated Battery State of Charge")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=report.dataset.time_sec,
            y=report.dataset.speed_kmh,
            mode="markers",
            name="Raw Irregular CSV Points",
            marker=dict(color="#EF553B", size=6, opacity=0.75),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=report.t_uniform,
            y=report.v_uniform_kmh,
            mode="lines",
            name="Interpolated Uniform Speed (km/h)",
            line=dict(color="#1F77B4", width=2.2),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=report.primary_ode.t,
            y=report.primary_ode.y,
            mode="lines",
            name=f"Battery SoC — {report.primary_ode.method.upper()} (%)",
            line=dict(color="#00CC96", width=2.8),
        ),
        secondary_y=True,
    )
    fig.update_xaxes(title_text="Time (s)")
    fig.update_yaxes(title_text="Speed (km/h)", secondary_y=False)
    fig.update_yaxes(title_text="Battery State of Charge (%)", secondary_y=True)
    fig.update_layout(height=420, hovermode="x unified", legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig, width="stretch")

    # Specs & Telemetry diagnostics
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("2. Active Vehicle & Environment Specs")
        specs_df = pd.DataFrame(
            [
                ("Vehicle Profile", report.profile.name),
                ("Usable Battery Capacity", f"{report.profile.battery_capacity_kwh:.2f} kWh"),
                ("Effective Mass (Curb + Payload)", f"{report.power.effective_mass_kg:.1f} kg"),
                ("Drag Coefficient / Frontal Area", f"Cd = {report.profile.drag_coeff:.3f}, A = {report.profile.frontal_area_m2:.2f} m²"),
                ("Rolling Resistance Crr", f"{report.profile.rolling_resistance:.4f}"),
                ("Drive / Regen Efficiency", f"{report.profile.drive_efficiency * 100:.0f}% / {report.profile.regen_efficiency * 100:.0f}%"),
                ("Active AC / Auxiliary Load", f"{report.power.effective_ac_kw:.2f} kW"),
                ("Headwind / Road Grade", f"{report.modifiers.headwind_kmh:+.1f} km/h, {report.modifiers.grade_pct:+.1f}%"),
            ],
            columns=["Parameter", "Value"],
        )
        st.dataframe(specs_df, width="stretch", hide_index=True)

    with c2:
        st.subheader("3. Drive-Cycle Sampling & Pipeline Profiling")
        stage_rows = [
            ("Raw CSV Points / Duration", f"{report.dataset.raw_point_count} pts over {report.dataset.duration_sec:.1f} s"),
            ("Raw Sampling Gaps (min / avg / max)", f"{report.dataset.min_gap_sec:.2f}s / {report.dataset.mean_gap_sec:.2f}s / {report.dataset.max_gap_sec:.2f}s"),
            ("Uniform Resampled Points", f"{len(report.t_uniform)} pts (Δt = {report.config.dt_resample}s)"),
            ("Peak Traction / Peak Regen Power", f"{report.power.peak_traction_kw:.2f} kW / {report.power.peak_regen_kw:.2f} kW"),
            ("Hard Accel / Regen Events", f"{len(report.differentiation.hard_accel_indices)} / {len(report.differentiation.regen_brake_indices)} timestamps"),
            ("Total Pipeline Latency (NFR-01 < 2000ms)", f"{report.elapsed_total_sec * 1000.0:.2f} ms"),
        ]
        st.dataframe(pd.DataFrame(stage_rows, columns=["Diagnostic", "Value"]), width="stretch", hide_index=True)

    with st.expander("Stage-by-Stage Execution Latency Breakdown (ms)", expanded=False):
        timings: Dict[str, float] = report.stage_timings_ms
        timing_df = pd.DataFrame(
            [{"Pipeline Stage": k.replace("_ms", "").title(), "Latency (ms)": round(v, 3)} for k, v in timings.items()]
        )
        st.dataframe(timing_df, width="stretch", hide_index=True)
