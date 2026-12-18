"""Streamlit Dashboard Page 4: Battery SoC ODE Simulator & Depletion Root-Finder (Labs 4-5, 11-12).

Implements SRS FR-08, FR-13.2 (Page 4), and Ticket #42:
- Overlaid SoC(t) trajectories for Euler, Improved Euler, RK2, RK3, RK4 vs fine-step RK4 reference.
- Live step-size h slider and voltage-sag coupling toggle demonstrating truncation error.
- Interactive step-size truncation study (log-log plot of global error vs step size h).
- Repeating-cycle depletion projection curve (SoC -> 0%) with automatic plug-in hook
  for Omer's Labs 4-5 Root-Finding comparison panel once merged.
"""

from __future__ import annotations

import importlib
from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ecoroute_core.ode import (
    ODE_SOLVER_LABELS,
    benchmark_ode_solvers,
    simulate_battery_soc,
    step_size_truncation_study,
)
from services.pipeline import SimulationReport


def render_ode_roots_page(report: SimulationReport) -> Dict[str, Any]:
    """Render Page 4 (Labs 11-12 Battery SoC ODEs + Labs 4-5 Depletion Root-Finder)."""
    st.header("Battery State of Charge (SoC) ODE Simulator & Depletion Analysis")
    st.caption(
        f"Labs 11–12 (Euler, Improved Euler, RK2, RK3, RK4) & Labs 4–5 (Depletion Root-Finding) | "
        f"Vehicle: **{report.profile.name}** ({report.profile.battery_capacity_kwh:.1f} kWh)"
    )

    with st.expander("Governing ODE & Runge-Kutta Formulas (Labs 11–12)", expanded=False):
        st.latex(
            r"\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{motor}}(t) + P_{\text{AC}}}{E_{\text{cap}} \cdot 3600}\times 100\%"
        )
        st.latex(
            r"\text{Euler: } y_{n+1} = y_n + h f(t_n, y_n), \qquad "
            r"\text{Improved Euler: } y_{n+1} = y_n + \frac{h}{2}\left[f(t_n,y_n) + f(t_{n+1}, y_n + h f(t_n,y_n))\right]"
        )
        st.latex(
            r"\text{RK4: } y_{n+1} = y_n + \frac{1}{6}(k_1 + 2k_2 + 2k_3 + k_4)"
        )

    c1, c2, c3 = st.columns([1.2, 1.2, 1.4])
    with c1:
        local_h = st.select_slider(
            "Comparison Step Size h (s)",
            options=[1.0, 2.0, 5.0, 10.0, 20.0],
            value=float(report.config.ode_step_h),
        )
    with c2:
        sag_coeff = st.slider(
            "SoC Voltage-Sag Coupling (k_sag)",
            min_value=0.0,
            max_value=0.20,
            value=float(report.config.soc_voltage_sag_coeff),
            step=0.01,
            help="Couples effective draw mildly to remaining SoC so f(t, SoC) depends on both t and SoC.",
        )
    with c3:
        selected_solvers = st.multiselect(
            "Overlay ODE Solvers",
            options=["euler", "improved_euler", "rk2", "rk3", "rk4"],
            default=["euler", "improved_euler", "rk3", "rk4"],
            format_func=lambda k: ODE_SOLVER_LABELS[k],
        )

    trip_duration = report.t_uniform[-1] - report.t_uniform[0]
    safe_h = min(float(local_h), max(0.5, trip_duration / 4.0))

    bench = benchmark_ode_solvers(
        t_grid=report.power.t,
        p_batt_kw=report.power.p_batt_kw,
        battery_capacity_kwh=report.profile.battery_capacity_kwh,
        initial_soc_pct=report.config.initial_soc_pct,
        step_h=safe_h,
        soc_voltage_sag_coeff=float(sag_coeff),
    )

    # 1. Overlaid 5-Solver SoC Trajectory Chart
    st.subheader("1. Overlaid Battery SoC Trajectories (Labs 11–12)")
    palette = {
        "euler": "#EF553B",
        "improved_euler": "#FFA15A",
        "rk2": "#AB63FA",
        "rk3": "#19D3F3",
        "rk4": "#00CC96",
    }
    fig_ode = go.Figure()
    ref_res = bench["reference"]
    fig_ode.add_trace(
        go.Scatter(
            x=ref_res.t,
            y=ref_res.y,
            mode="lines",
            name=f"Fine RK4 Reference (h={bench['reference_h']:.2f}s)",
            line=dict(color="#111111", width=2.5, dash="dot"),
        )
    )
    for key in selected_solvers:
        res = bench["results"][key]
        fig_ode.add_trace(
            go.Scatter(
                x=res.t,
                y=res.y,
                mode="lines+markers",
                name=ODE_SOLVER_LABELS[key],
                line=dict(color=palette[key], width=2.2),
                marker=dict(size=4),
            )
        )
    fig_ode.update_layout(
        xaxis_title="Time (s)",
        yaxis_title="Battery State of Charge (%)",
        height=400,
        hovermode="x unified",
        legend=dict(orientation="h", y=1.12),
    )
    st.plotly_chart(fig_ode, width="stretch")

    # 2. Benchmark Table + Error Bar Chart
    st.subheader(f"2. ODE Solver Accuracy & Runtime Benchmark (h = {safe_h:.2f} s)")
    summary_df = pd.DataFrame(
        [
            {
                "Solver": r["label"],
                "Order": f"O(h^{r['order']})",
                "Steps": r["num_steps"],
                "Func Evals": r["function_evals"],
                "Final SoC (%)": round(r["final_soc_pct"], 6),
                "SoC Drop (%)": round(r["soc_drop_pct"], 5),
                "Final Abs Err (% pts)": float(f"{r['final_abs_error']:.3e}"),
                "Max Abs Err (% pts)": float(f"{r['max_abs_error']:.3e}"),
                "Runtime (ms)": round(r["elapsed_ms"], 3),
            }
            for r in bench["summary_rows"]
        ]
    )
    st.dataframe(summary_df, width="stretch", hide_index=True)

    # 3. Step-Size Truncation Error Study
    st.subheader("3. Step-Size Truncation Error Study (Global Error vs. Step Size h)")
    study_rows = step_size_truncation_study(
        t_grid=report.power.t,
        p_batt_kw=report.power.p_batt_kw,
        battery_capacity_kwh=report.profile.battery_capacity_kwh,
        initial_soc_pct=report.config.initial_soc_pct,
        step_sizes=(1.0, 2.0, 5.0, 10.0, 20.0),
        soc_voltage_sag_coeff=float(sag_coeff),
    )
    study_df = pd.DataFrame(study_rows)
    fig_err = go.Figure()
    for key in ("euler", "improved_euler", "rk2", "rk3", "rk4"):
        fig_err.add_trace(
            go.Scatter(
                x=study_df["step_h_sec"],
                y=[max(v, 1e-14) for v in study_df[f"{key}_abs_error"]],
                mode="lines+markers",
                name=ODE_SOLVER_LABELS[key],
                line=dict(color=palette[key], width=2.2),
            )
        )
    fig_err.update_layout(
        xaxis_title="Step Size h (s)",
        yaxis_title="Global Final-SoC Abs Error (% pts, log scale)",
        yaxis_type="log",
        height=360,
        hovermode="x unified",
        legend=dict(orientation="h", y=1.12),
    )
    st.plotly_chart(fig_err, width="stretch")

    # 4. Projected Full Depletion Curve & Plug-In Hook for Omer's Labs 4-5 Root-Finding Panel
    st.divider()
    st.subheader("4. Battery Depletion Projection (SoC = 0% & 15% Reserve — Labs 4–5)")
    if report.projected_depletion_sec is not None:
        proj_end = max(trip_duration, report.projected_depletion_sec * 1.15)
        proj_h = max(2.0, proj_end / 250.0)
        proj_ode = simulate_battery_soc(
            t_grid=report.power.t,
            p_batt_kw=report.power.p_batt_kw,
            battery_capacity_kwh=report.profile.battery_capacity_kwh,
            initial_soc_pct=report.config.initial_soc_pct,
            method="rk4",
            step_h=proj_h,
            t_end=proj_end,
            repeat_cycle=True,
            soc_voltage_sag_coeff=float(sag_coeff),
        )
        m1, m2, m3 = st.columns(3)
        zero_t = proj_ode.metadata.get("first_zero_crossing_t") or report.projected_depletion_sec
        m1.metric("Projected Time to 0% SoC", f"{zero_t / 60.0:.1f} min ({zero_t / 3600.0:.2f} hr)")
        m2.metric(
            "Estimated Remaining Range",
            f"{report.projected_remaining_range_km:.1f} km"
            if report.projected_remaining_range_km is not None
            else "N/A",
        )
        m3.metric("Projection Cycles Repeated", f"{proj_end / max(trip_duration, 1.0):.1f}×")

        fig_proj = go.Figure()
        fig_proj.add_trace(
            go.Scatter(
                x=[tv / 60.0 for tv in proj_ode.t],
                y=proj_ode.y,
                mode="lines",
                name="Projected RK4 SoC(t)",
                line=dict(color="#1F77B4", width=2.5),
            )
        )
        fig_proj.add_hline(y=15.0, line_dash="dash", line_color="#FFA15A", annotation_text="15% Low-Battery Reserve")
        fig_proj.add_hline(y=0.0, line_dash="dot", line_color="#EF553B", annotation_text="0% Empty Battery")
        fig_proj.update_layout(
            xaxis_title="Projected Driving Time (minutes)",
            yaxis_title="Battery State of Charge (%)",
            height=340,
            hovermode="x unified",
        )
        st.plotly_chart(fig_proj, width="stretch")

        # Dynamic plug-in hook for Omer's Labs 4-5 Root-Finding UI if merged
        try:
            roots_ui = importlib.import_module("ui.page_roots")
            if hasattr(roots_ui, "render_roots_section"):
                roots_ui.render_roots_section(proj_ode, report)
        except ImportError:
            st.info(
                "Labs 4–5 Root-Finding convergence panel (Bisection, False Position, Newton-Raphson, Fixed-Point) "
                "is assigned to **@omer9618** (Tickets #30–#32, #43) and will plug in here automatically once merged."
            )
    else:
        st.warning("Net battery power over this drive cycle is <= 0 kW (net charging), so battery does not deplete.")

    return {"benchmark": bench, "truncation_study": study_rows}
