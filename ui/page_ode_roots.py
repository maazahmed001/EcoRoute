"""Streamlit Dashboard Page 4: Battery SoC ODE & Depletion Root-Finder (Labs 4-5, 11-12).

Implements SRS FR-13.2 (Page 4), FR-08, FR-09, NFR-06, NFR-07, and Issue #43:
- 5-solver Battery SoC ODE comparison (Euler, Improved Euler, RK2, RK3, RK4) with step-size
  truncation error benchmark vs fine-step RK4 reference.
- IVT root-existence badge, 0% empty depletion and 15% charging-reserve predictions
  (with automatic repeating-cycle projection when single drive cycle does not deplete battery).
- Side-by-side 4-method root-finding table (Bisection, False Position, Newton-Raphson,
  Fixed-Point), log-scale convergence plot, iteration-count bar chart, and per-iteration tables.
- Interactive Edge-Case Diagnostic Playground proving graceful alerts on non-bracketing,
  zero-derivative, diverging fixed-point, and False Position stagnation inputs.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from ecoroute_core.ode import benchmark_soc_ode_solvers, step_size_truncation_study
from ecoroute_core.roots import (
    benchmark_soc_root_finders,
    bisection,
    false_position,
    fixed_point,
    newton_raphson,
)
from physics.ev_model import EVProfile, PowerBreakdown
from ui.design_system import (
    DESIGN_TOKENS,
    PLOTLY_COLORWAY,
    apply_ecoroute_figure_theme,
    render_chart_caption,
    render_chip_row,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_status_banner,
)


def build_ode_roots_context(
    profile: EVProfile,
    power: PowerBreakdown,
    initial_soc_pct: float = 90.0,
    ode_step_h: float = 5.0,
    root_tol: float = 1e-6,
    allow_cycle_projection: bool = True,
) -> Dict[str, Any]:
    """Compute Labs 4-5 & 11-12 ODE and Root-Finding data artifacts decoupled from Streamlit."""
    ode_bench = benchmark_soc_ode_solvers(
        t_grid=power.t,
        p_batt_kw=power.p_batt_kw,
        battery_capacity_kwh=profile.battery_capacity_kwh,
        initial_soc_pct=initial_soc_pct,
        step_h=ode_step_h,
    )
    ref = ode_bench["reference"]

    # Sample fine RK4 reference onto power.t so distance integration aligns exactly
    def _sample_ref(tq: float) -> float:
        xs, ys = ref.t, ref.y
        if tq <= xs[0]:
            return ys[0]
        if tq >= xs[-1]:
            return ys[-1]
        lo, hi = 0, len(xs) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if xs[mid + 1] < tq:
                lo = mid + 1
            else:
                hi = mid
        frac = (tq - xs[lo]) / (xs[lo + 1] - xs[lo])
        return ys[lo] + frac * (ys[lo + 1] - ys[lo])

    soc_on_grid = [_sample_ref(ti) for ti in power.t]

    roots_0 = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=soc_on_grid,
        speed_kmh_series=power.speed_kmh,
        target_soc=0.0,
        tol=root_tol,
        allow_cycle_projection=allow_cycle_projection,
    )
    roots_15 = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=soc_on_grid,
        speed_kmh_series=power.speed_kmh,
        target_soc=15.0,
        tol=root_tol,
        allow_cycle_projection=allow_cycle_projection,
    )

    ode_df = pd.DataFrame(
        [
            {
                "ODE Method": r["method"],
                "Step h (s)": round(r["step_h"], 3),
                "Steps": r["num_steps"],
                "Final SoC (%)": round(r["final_soc_pct"], 5),
                "Cycle Drop (%)": round(r["soc_drop_pct"], 5),
                "End Error vs Ref (%)": f"{r['end_abs_error_pct']:.3e}",
                "Max Error vs Ref (%)": f"{r['max_abs_error_pct']:.3e}",
            }
            for r in ode_bench["summary_rows"]
        ]
    )

    def _format_roots_df(bench: Dict[str, Any]) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        for r in bench["summary_rows"]:
            rows.append(
                {
                    "Root-Finder": r["method"],
                    "Status": "Converged" if r["converged"] else "Failed / Halted",
                    "Depletion Time (s)": None if r["root_time_sec"] is None else round(r["root_time_sec"], 3),
                    "Depletion Time (min)": None if r["root_time_min"] is None else round(r["root_time_min"], 2),
                    "Predicted Range (km)": None if r["predicted_range_km"] is None else round(r["predicted_range_km"], 2),
                    "Iterations": r["iterations"],
                    "Final |f(t*)|": None if r["final_residual"] is None else f"{r['final_residual']:.3e}",
                    "Diagnostic": r["warning"] or "Nominal",
                }
            )
        return pd.DataFrame(rows)

    return {
        "ode_benchmark": ode_bench,
        "ode_df": ode_df,
        "roots_0": roots_0,
        "roots_15": roots_15,
        "roots_0_df": _format_roots_df(roots_0),
        "roots_15_df": _format_roots_df(roots_15),
    }


def _run_edge_case_demo(case_key: str) -> Dict[str, Any]:
    """Execute one of four adversarial root-finding cases to verify NFR-06 UI alerts."""
    if case_key == "unbracketed":
        res = bisection(lambda x: x * x + 1.0, 0.0, 5.0, tol=1e-6)
        return {"title": "Non-Bracketing Interval (Bisection on f(x) = x² + 1 over [0, 5])", "result": res}
    if case_key == "zero_derivative":
        res = newton_raphson(lambda x: x**3 - 3.0 * x + 1.0, df=lambda x: 3.0 * x**2 - 3.0, x0=1.0, tol=1e-6)
        return {"title": "Zero Derivative Guard (Newton-Raphson on x³ - 3x + 1 at x₀ = 1.0)", "result": res}
    if case_key == "diverging_fixed_point":
        res = fixed_point(lambda x: 2.5 * x + 1.0, x0=1.0, tol=1e-6, max_iter=30)
        return {"title": "Diverging Fixed-Point Map (g(x) = 2.5x + 1, |g'(x₀)| = 2.5 >= 1)", "result": res}
    # False position stagnation on convex x^10 - 1 on [0, 1.3]
    res = false_position(lambda x: x**10 - 1.0, 0.0, 1.3, tol=1e-6, max_iter=40, stagnation_threshold=5)
    return {"title": "False Position Stagnation (f(x) = x¹⁰ - 1 over [0, 1.3])", "result": res}


def render_ode_roots_page(
    profile: EVProfile,
    power: PowerBreakdown,
    initial_soc_pct: float = 90.0,
    ode_step_h: float = 5.0,
    root_tol: float = 1e-6,
) -> Dict[str, Any]:
    """Render Page 4 (Labs 4-5 & 11-12: SoC ODEs & Depletion Root-Finders) in Streamlit."""
    import plotly.graph_objects as go
    import streamlit as st

    render_page_header(
        title="Battery SoC ODE & Depletion Root-Finding",
        subtitle=(
            f"Vehicle: {profile.name} ({profile.battery_capacity_kwh:.1f} kWh) starting at {initial_soc_pct:.0f}% SoC. "
            "Compare 5 ODE solvers and solve exact 0% empty and 15% reserve timestamps across 4 root-finders."
        ),
        lab_code="Labs 4–5, 11–12",
    )

    with st.expander("Governing ODE & Root-Finding Formulas (Labs 4–5, 11–12)", expanded=False):
        st.latex(
            r"\frac{d(\text{SoC})}{dt} = -\frac{P_{\text{batt}}(t)}{E_{\text{cap}} \cdot 3600}\times 100\%"
            r"\qquad \text{(Labs 11–12: Battery State-of-Charge IVP)}"
        )
        st.latex(
            r"c_{\text{Bis}} = \frac{a+b}{2},\quad "
            r"c_{\text{FP}} = a - \frac{f(a)(b-a)}{f(b)-f(a)},\quad "
            r"x_{k+1}^{\text{NR}} = x_k - \frac{f(x_k)}{f'(x_k)},\quad "
            r"x_{k+1}^{\text{FP}} = g(x_k)"
        )

    c1, c2, c3 = st.columns([1.2, 1.2, 1.6])
    with c1:
        step_h = st.selectbox(
            "ODE Step Size h (s)",
            options=[1.0, 2.0, 5.0, 10.0, 20.0],
            index=[1.0, 2.0, 5.0, 10.0, 20.0].index(ode_step_h) if ode_step_h in [1.0, 2.0, 5.0, 10.0, 20.0] else 2,
            key="page4_step_h",
        )
    with c2:
        threshold_choice = st.radio(
            "Inspect Depletion Threshold",
            options=["0% Empty Battery", "15% Low-Battery Reserve"],
            horizontal=True,
            key="page4_threshold",
        )
    with c3:
        allow_proj = st.checkbox(
            "Project repeating cycle to depletion",
            value=True,
            key="page4_allow_proj",
        )

    ctx = build_ode_roots_context(
        profile=profile,
        power=power,
        initial_soc_pct=initial_soc_pct,
        ode_step_h=float(step_h),
        root_tol=float(root_tol),
        allow_cycle_projection=allow_proj,
    )

    r0 = ctx["roots_0"]
    r15 = ctx["roots_15"]
    active_bench = r0 if threshold_choice.startswith("0%") else r15
    active_df = ctx["roots_0_df"] if threshold_choice.startswith("0%") else ctx["roots_15_df"]
    ivt = active_bench["ivt"]

    # IVT Verification Badge & Projection Status
    chips = []
    if ivt is not None and ivt.root_guaranteed and active_bench["model"]["depletes"]:
        chips.append((f"IVT Verified: f(a)·f(b) < 0 on [{ivt.interval[0]:.0f}s, {ivt.interval[1]:.0f}s]", "success"))
    else:
        chips.append(("IVT Not Bracketed on Active Window", "warning"))
    if active_bench["model"]["projected"]:
        chips.append((f"Projected over {active_bench['model']['projected_cycles']:.1f}× repeated cycles", "info"))
    chips.append((f"Tolerance ε = {root_tol:.0e}", "info"))
    render_chip_row(chips)

    # Top KPI Strip for Both 0% and 15% Thresholds
    t0_str = f"{r0['consensus_time_sec'] / 60.0:.1f} min" if r0["consensus_time_sec"] is not None else "No depletion"
    rng0_str = f"{r0['consensus_range_km']:.1f} km projected" if r0["consensus_range_km"] is not None else "Cycle net gain/short"
    t15_str = f"{r15['consensus_time_sec'] / 60.0:.1f} min" if r15["consensus_time_sec"] is not None else "N/A"
    rng15_str = f"{r15['consensus_range_km']:.1f} km to reserve" if r15["consensus_range_km"] is not None else "Below or no drain"

    conv_rows = [r for r in active_bench["summary_rows"] if r["converged"]]
    fastest = min(conv_rows, key=lambda r: r["iterations"]) if conv_rows else None
    spread_s = active_bench["max_agreement_spread_sec"]

    render_kpi_strip(
        [
            {"label": "0% Empty Battery", "value": t0_str, "sub": rng0_str, "tone": "danger"},
            {"label": "15% Charging Reserve", "value": t15_str, "sub": rng15_str, "tone": "volt"},
            {
                "label": "Fastest Converger",
                "value": f"{fastest['iterations']} iters" if fastest else "N/A",
                "sub": fastest["method"] if fastest else "No method converged",
                "tone": "primary",
            },
            {
                "label": "Cross-Method Spread",
                "value": f"{spread_s:.2e} s" if spread_s is not None else "N/A",
                "sub": f"{len(conv_rows)}/4 solvers converged",
                "tone": "cobalt",
            },
        ]
    )

    if not active_bench["model"]["depletes"]:
        render_status_banner(
            "Depletion Threshold Not Reached",
            active_bench["model"]["reason"],
            tone="warning",
        )

    # 1. Battery SoC ODE 5-Solver Comparison (Labs 11-12)
    render_section_heading("1. Battery State-of-Charge ODE Trajectories (Labs 11–12)")
    fig_ode = go.Figure()
    ref = ctx["ode_benchmark"]["reference"]
    fig_ode.add_trace(
        go.Scatter(
            x=ref.t,
            y=ref.y,
            mode="lines",
            name=f"RK4 Fine Reference (h={ref.step_h:.2g}s)",
            line=dict(color=DESIGN_TOKENS["text"], width=2.6),
        )
    )
    ode_styles = [
        ("euler", "Euler (O(h))", DESIGN_TOKENS["danger"], "dash"),
        ("improved_euler", "Improved Euler (O(h²))", DESIGN_TOKENS["volt"], "dot"),
        ("rk2", "RK2 Midpoint (O(h²))", "#0F766E", "dashdot"),
        ("rk3", "RK3 Kutta (O(h³))", DESIGN_TOKENS["cobalt"], "longdash"),
        ("rk4", f"RK4 (h={step_h:g}s)", DESIGN_TOKENS["primary"], "solid"),
    ]
    for key, label, color, dash in ode_styles:
        res = ctx["ode_benchmark"]["results"][key]
        fig_ode.add_trace(
            go.Scatter(
                x=res.t,
                y=res.y,
                mode="lines",
                name=label,
                line=dict(color=color, width=1.8, dash=dash),
            )
        )
    apply_ecoroute_figure_theme(
        fig_ode,
        height=390,
        xaxis_title="Trip Time (s)",
        yaxis_title="Battery State of Charge (%)",
    )
    st.plotly_chart(fig_ode, width="stretch")
    render_chart_caption(
        f"Figure 4.1: All 5 numerical ODE solvers evaluated at step size h = {step_h:g} s against a fine RK4 reference "
        f"(h = {ref.step_h:.2g} s). Increase h to 10–20 s to observe first-order Euler truncation drift."
    )
    st.dataframe(ctx["ode_df"], width="stretch", hide_index=True)

    with st.expander("Step-Size Truncation Error Study (h = 1, 2, 5, 10, 20 s)", expanded=False):
        trunc_rows = step_size_truncation_study(
            t_grid=power.t,
            p_batt_kw=power.p_batt_kw,
            battery_capacity_kwh=profile.battery_capacity_kwh,
            initial_soc_pct=initial_soc_pct,
            step_sizes=(1.0, 2.0, 5.0, 10.0, 20.0),
            soc_voltage_sag_coeff=0.05,
        )
        fig_trunc = go.Figure()
        for key, label, color in [
            ("euler", "Euler O(h)", DESIGN_TOKENS["danger"]),
            ("improved_euler", "Improved Euler O(h²)", DESIGN_TOKENS["volt"]),
            ("rk2", "RK2 O(h²)", "#0F766E"),
            ("rk3", "RK3 O(h³)", DESIGN_TOKENS["cobalt"]),
            ("rk4", "RK4 O(h⁴)", DESIGN_TOKENS["primary"]),
        ]:
            fig_trunc.add_trace(
                go.Scatter(
                    x=[r["step_h_sec"] for r in trunc_rows],
                    y=[max(r[f"{key}_abs_error"], 1e-16) for r in trunc_rows],
                    mode="lines+markers",
                    name=label,
                    line=dict(color=color, width=2.0),
                )
            )
        apply_ecoroute_figure_theme(
            fig_trunc,
            height=340,
            xaxis_title="Step Size h (s)",
            yaxis_title="Global End Error vs Fine RK4 (% SoC, log)",
        )
        fig_trunc.update_xaxes(type="log")
        fig_trunc.update_yaxes(type="log")
        st.plotly_chart(fig_trunc, width="stretch")
        render_chart_caption(
            "Figure 4.1b: Log-log global truncation error growth with step size h (with mild 5% SoC voltage sag coupling)."
        )

    # 2. Root-Finding Convergence Benchmark & Plots (Labs 4-5)
    render_section_heading(f"2. Root-Finding Solver Comparison — {threshold_choice} (Labs 4–5)")
    if not active_df.empty:
        st.dataframe(active_df, width="stretch", hide_index=True)

    col_conv, col_bar = st.columns([1.45, 1.0])
    with col_conv:
        fig_conv = go.Figure()
        method_meta = [
            ("bisection", "Bisection (Lab 4)", DESIGN_TOKENS["cobalt"]),
            ("false_position", "False Position (Lab 4)", DESIGN_TOKENS["volt"]),
            ("newton_raphson", "Newton-Raphson (Lab 5)", DESIGN_TOKENS["primary"]),
            ("fixed_point", "Fixed-Point (Lab 5)", DESIGN_TOKENS["danger"]),
        ]
        has_traces = False
        for key, label, color in method_meta:
            hist = active_bench["results"][key].history
            if not hist:
                continue
            ks = [row["k"] for row in hist]
            errs = [max(abs(row.get("abs_error", abs(row.get("f_x", 1e-16)))), 1e-16) for row in hist]
            fig_conv.add_trace(
                go.Scatter(
                    x=ks,
                    y=errs,
                    mode="lines+markers",
                    name=label,
                    line=dict(color=color, width=2.1),
                    marker=dict(size=5),
                )
            )
            has_traces = True

        apply_ecoroute_figure_theme(
            fig_conv,
            height=360,
            xaxis_title="Iteration k",
            yaxis_title="|Δx_k| Step Error (log scale)",
        )
        fig_conv.update_yaxes(type="log")
        if has_traces:
            st.plotly_chart(fig_conv, width="stretch")
            render_chart_caption(
                "Figure 4.2: Log-scale convergence decay contrasting quadratic Newton-Raphson convergence against "
                "linear Bisection, False Position, and Fixed-Point contraction."
            )
        else:
            render_status_banner("Convergence Plot Unavailable", "No root iterations executed because threshold was not bracketed.", tone="info")

    with col_bar:
        fig_iters = go.Figure()
        if active_bench["summary_rows"]:
            bar_labels = [r["method"].split(" (")[0] for r in active_bench["summary_rows"]]
            bar_vals = [r["iterations"] for r in active_bench["summary_rows"]]
            bar_colors = [
                DESIGN_TOKENS["primary"] if r["converged"] else DESIGN_TOKENS["danger"]
                for r in active_bench["summary_rows"]
            ]
            fig_iters.add_trace(
                go.Bar(
                    x=bar_labels,
                    y=bar_vals,
                    marker_color=bar_colors,
                    text=[str(v) for v in bar_vals],
                    textposition="outside",
                    name="Iterations",
                )
            )
            apply_ecoroute_figure_theme(
                fig_iters,
                height=360,
                xaxis_title="Numerical Method",
                yaxis_title="Iterations to Converge",
                legend_top=False,
            )
            st.plotly_chart(fig_iters, width="stretch")
            render_chart_caption("Figure 4.3: Iteration count to satisfy tolerance ε across all 4 root-finders.")

    # 3. Per-Iteration Tables (FR-09.4)
    render_section_heading("3. Per-Iteration Root-Finding Trace Tables")
    t_bis, t_fp, t_nr, t_fix = st.tabs(
        ["Bisection (Lab 4)", "False Position (Lab 4)", "Newton-Raphson (Lab 5)", "Fixed-Point (Lab 5)"]
    )
    for tab, key in [(t_bis, "bisection"), (t_fp, "false_position"), (t_nr, "newton_raphson"), (t_fix, "fixed_point")]:
        with tab:
            res = active_bench["results"][key]
            if res.warning:
                render_status_banner("Solver Diagnostic", res.warning, tone="warning")
            if res.history:
                df_hist = pd.DataFrame(res.history)
                st.dataframe(df_hist, width="stretch", hide_index=True)
            else:
                st.caption(res.message)

    # 4. Edge-Case Safeguard Playground (NFR-06 / Ticket #43 & #47)
    render_section_heading("4. Root-Finder Edge-Case & Safeguard Diagnostics")
    edge_choice = st.selectbox(
        "Inspect Adversarial Numerical Failure Case (Zero Crash Verification)",
        options=["unbracketed", "zero_derivative", "diverging_fixed_point", "stagnation"],
        format_func=lambda k: {
            "unbracketed": "Non-Bracketing Interval (IVT Violation)",
            "zero_derivative": "Zero Derivative in Newton-Raphson (|f'(x)| < 1e-15)",
            "diverging_fixed_point": "Diverging Fixed-Point Map (|g'(x₀)| >= 1)",
            "stagnation": "False Position One-Sided Endpoint Stagnation",
        }[k],
        key="page4_edge_demo",
    )
    demo = _run_edge_case_demo(edge_choice)
    dres = demo["result"]
    banner_tone = "warning" if dres.converged else "danger"
    render_status_banner(
        demo["title"],
        dres.warning or dres.message,
        tone=banner_tone,
    )
    if dres.history:
        with st.expander("View Diagnostic Iteration Log", expanded=False):
            st.dataframe(pd.DataFrame(dres.history), width="stretch", hide_index=True)

    return ctx
