"""Streamlit Dashboard Page 2: Telemetry Interpolation & Acceleration (Labs 6-8).

Implements SRS FR-13.2 (Page 2), FR-03, FR-04, FR-05, and NFR-07:
- Raw irregular CSV telemetry vs. uniform resampled speed curve (Divided Diff / Lagrange).
- Local 4-point windowed cubic guard vs. global polynomial Runge's phenomenon comparison.
- Interactive Divided, Forward, and Backward Difference Tables + arbitrary timestamp query.
- Corrected Newton Forward/Backward acceleration dv/dt chart with hard-accel & regen zones.
- Styled with EcoRoute's Volt Paper & Graphite Telemetry design system.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from ecoroute_core.differentiation import (
    DEFAULT_HARD_ACCEL_MS2,
    DEFAULT_REGEN_BRAKE_MS2,
    differentiate_series,
)
from ecoroute_core.interpolation import (
    backward_difference_table,
    compare_windowed_vs_global,
    divided_difference_table,
    forward_difference_table,
    lagrange_interpolate,
    newton_backward,
    newton_divided_diff,
    newton_forward,
    resample_uniform,
)
from ui.design_system import (
    DESIGN_TOKENS,
    apply_ecoroute_figure_theme,
    render_chart_caption,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_status_banner,
)


def format_difference_table_df(
    x_nodes: Sequence[float],
    table: Sequence[Sequence[Optional[float]]],
    prefix: str = "Δ",
) -> pd.DataFrame:
    """Convert a 2D numerical difference table into a labeled DataFrame for display."""
    n = len(x_nodes)
    columns = ["t (s)", "v (km/h)"] + [f"{prefix}^{k} v" for k in range(1, n)]
    rows: List[List[Optional[float]]] = []
    for i in range(n):
        row_vals: List[Optional[float]] = [round(float(x_nodes[i]), 4)]
        for k in range(n):
            cell = table[i][k] if i < len(table) and k < len(table[i]) else None
            row_vals.append(None if cell is None else round(float(cell), 6))
        rows.append(row_vals)
    return pd.DataFrame(rows, columns=columns)


def build_interp_diff_context(
    t_raw: Sequence[float],
    v_raw_kmh: Sequence[float],
    dt: float = 1.0,
    interp_method: str = "divided_diff",
    window: Optional[int] = 4,
    diff_order: int = 3,
    query_t: Optional[float] = None,
    include_runge_comparison: bool = False,
) -> Dict[str, Any]:
    """Compute all Lab 6-8 data artifacts cleanly decoupled from Streamlit widgets."""
    resampled = resample_uniform(
        t_raw,
        v_raw_kmh,
        dt=dt,
        method=interp_method,
        window=window,
        clamp_non_negative=True,
    )
    t_uni = list(resampled.query_x)
    v_uni = list(resampled.value)

    diff_res = differentiate_series(
        t_uni,
        v_uni,
        order=diff_order,
        input_unit="kmh",
    )

    runge_data = (
        compare_windowed_vs_global(t_raw, v_raw_kmh, dt=dt, method=interp_method, window=window or 4)
        if include_runge_comparison
        else None
    )

    # Local 6-point slices for readable difference tables (start & end of uniform grid)
    slice_len = min(6, len(t_uni))
    fwd_t, fwd_v = t_uni[:slice_len], v_uni[:slice_len]
    bwd_t, bwd_v = t_uni[-slice_len:], v_uni[-slice_len:]

    raw_slice_len = min(6, len(t_raw))
    dd_t = [float(x) for x in t_raw[:raw_slice_len]]
    dd_v = [float(y) for y in v_raw_kmh[:raw_slice_len]]

    fwd_table_df = format_difference_table_df(fwd_t, forward_difference_table(fwd_v), prefix="Δ")
    bwd_table_df = format_difference_table_df(bwd_t, backward_difference_table(bwd_v), prefix="∇")
    dd_table_df = format_difference_table_df(dd_t, divided_difference_table(dd_t, dd_v), prefix="f[...]")

    # Arbitrary timestamp query comparing Lab 6 (Forward/Backward on local uniform window) & Lab 7
    q_t = float(query_t) if query_t is not None else float(t_uni[len(t_uni) // 2])
    dd_q = newton_divided_diff(t_raw, v_raw_kmh, q_t, window=window)
    lag_q = lagrange_interpolate(t_raw, v_raw_kmh, q_t, window=window)

    # Local 5-point uniform window around q_t for Lab 6 Forward vs Backward comparison
    u_win = min(5, len(t_uni))
    nearest_idx = min(range(len(t_uni)), key=lambda i: abs(t_uni[i] - q_t))
    start_idx = max(0, min(nearest_idx - u_win // 2, len(t_uni) - u_win))
    local_t = t_uni[start_idx : start_idx + u_win]
    local_v = v_uni[start_idx : start_idx + u_win]
    nf_q = newton_forward(local_t, local_v, q_t)
    nb_q = newton_backward(local_t, local_v, q_t)

    return {
        "t_raw": [float(x) for x in t_raw],
        "v_raw_kmh": [float(y) for y in v_raw_kmh],
        "t_uniform": t_uni,
        "v_uniform_kmh": v_uni,
        "resampled": resampled,
        "differentiation": diff_res,
        "runge_comparison": runge_data,
        "forward_table_df": fwd_table_df,
        "backward_table_df": bwd_table_df,
        "divided_diff_table_df": dd_table_df,
        "query_summary": {
            "query_t": q_t,
            "divided_diff_kmh": float(dd_q.value),
            "lagrange_kmh": float(lag_q.value),
            "newton_forward_kmh": float(nf_q.value),
            "newton_backward_kmh": float(nb_q.value),
            "lagrange_basis_weights": lag_q.basis_weights,
            "local_uniform_window": (local_t[0], local_t[-1]),
        },
    }


def render_interp_diff_page(
    t_raw: Sequence[float],
    v_raw_kmh: Sequence[float],
    trip_name: str = "Selected Drive Cycle",
) -> Dict[str, Any]:
    """Render Page 2 (Labs 6-8: Interpolation & Acceleration) in Streamlit."""
    import plotly.graph_objects as go
    import streamlit as st

    duration = float(t_raw[-1]) - float(t_raw[0])
    render_page_header(
        title="Interpolation & Acceleration Analysis",
        subtitle=(
            f"Active trip: {trip_name} ({len(t_raw)} irregular telemetry points over {duration:.1f} s). "
            "Resample uneven speed logs onto a uniform time grid and compute instantaneous dv/dt."
        ),
        lab_code="Labs 6–8",
    )

    with st.expander("Governing Numerical Formulas (Labs 6–8)", expanded=False):
        st.latex(
            r"P_{\text{DD}}(x) = f[x_0] + \sum_{k=1}^{m-1} f[x_0,\dots,x_k]\prod_{j=0}^{k-1}(x - x_j)"
            r"\qquad \text{(Lab 7: Newton Divided Difference)}"
        )
        st.latex(
            r"P_{\text{Lag}}(x) = \sum_{i=0}^{m-1} y_i \prod_{j \ne i}\frac{x - x_j}{x_i - x_j}"
            r"\qquad \text{(Lab 7: Lagrange Basis)}"
        )
        st.latex(
            r"\left.\frac{dv}{dt}\right|_{t_0} = \frac{1}{h}\sum_{i=1}^{k}(-1)^{i-1}\frac{\Delta^i v_0}{i},"
            r"\qquad \left.\frac{dv}{dt}\right|_{t_n} = \frac{1}{h}\sum_{i=1}^{k}\frac{\nabla^i v_n}{i}"
            r"\qquad \text{(Lab 8: Corrected Forward/Backward Diff)}"
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        interp_choice = st.selectbox(
            "Resampling Method (Lab 7)",
            options=["divided_diff", "lagrange"],
            format_func=lambda m: (
                "Newton's Divided Difference" if m == "divided_diff" else "Lagrange Interpolation"
            ),
            key="interp_method_select",
        )
    with c2:
        dt = st.selectbox("Uniform Step Δt (s)", options=[0.5, 1.0, 2.0], index=1, key="interp_dt_select")
    with c3:
        diff_order = st.selectbox("Differentiation Order k (Lab 8)", options=[1, 2, 3, 4], index=2, key="diff_order_select")
    with c4:
        show_runge = st.checkbox("Global Polynomial (Runge)", value=False, key="interp_runge_toggle")

    t_min, t_max = float(t_raw[0]), float(t_raw[-1])
    query_t = st.slider(
        "Query Arbitrary Timestamp t* (s) — Lab 6 vs. Lab 7 Estimate",
        min_value=t_min,
        max_value=t_max,
        value=round(0.5 * (t_min + t_max), 2),
        step=0.25,
        key="interp_query_t",
    )

    ctx = build_interp_diff_context(
        t_raw=t_raw,
        v_raw_kmh=v_raw_kmh,
        dt=float(dt),
        interp_method=interp_choice,
        window=4,
        diff_order=int(diff_order),
        query_t=float(query_t),
        include_runge_comparison=show_runge,
    )

    # 1. Raw Irregular vs Uniform Resampled Speed Plot
    render_section_heading("1. Irregular Telemetry vs. Uniform Resampled Speed Curve")
    fig_speed = go.Figure()
    fig_speed.add_trace(
        go.Scatter(
            x=ctx["t_uniform"],
            y=ctx["v_uniform_kmh"],
            mode="lines",
            name=f"Windowed Cubic ({interp_choice}, Δt={dt}s)",
            line=dict(color=DESIGN_TOKENS["cobalt"], width=2.4),
        )
    )
    fig_speed.add_trace(
        go.Scatter(
            x=ctx["t_raw"],
            y=ctx["v_raw_kmh"],
            mode="markers",
            name="Raw Irregular CSV Samples",
            marker=dict(
                color=DESIGN_TOKENS["volt"],
                size=7,
                line=dict(color=DESIGN_TOKENS["bg"], width=1.1),
            ),
        )
    )

    if show_runge and ctx["runge_comparison"] is not None:
        rc = ctx["runge_comparison"]
        fig_speed.add_trace(
            go.Scatter(
                x=rc["t_uniform"],
                y=rc["v_global"],
                mode="lines",
                name=f"Global Degree-{rc['global_degree']} Polynomial (Runge)",
                line=dict(color=DESIGN_TOKENS["danger"], width=1.9, dash="dot"),
            )
        )
        if rc["runge_detected"]:
            render_status_banner(
                "Runge's Phenomenon Detected",
                (
                    f"Global degree-{rc['global_degree']} polynomial overshoots raw speed bounds by "
                    f"{rc['global_max_overshoot']:.1f} km/h compared to {rc['windowed_max_overshoot']:.1f} km/h "
                    "for the local 4-point windowed cubic guard."
                ),
                tone="warning",
            )
        else:
            render_status_banner(
                "Windowed vs. Global Polynomial Comparison",
                f"Maximum absolute deviation is {rc['max_abs_difference']:.2f} km/h (global degree {rc['global_degree']}).",
                tone="info",
            )

    apply_ecoroute_figure_theme(
        fig_speed,
        height=400,
        xaxis_title="Time (s)",
        yaxis_title="Speed (km/h)",
    )
    st.plotly_chart(fig_speed, width="stretch")
    render_chart_caption(
        f"Figure 2.1: {len(t_raw)} uneven CSV samples (copper markers) resampled onto {len(ctx['t_uniform'])} "
        f"uniform {dt:g} s grid points using local 4-point windowed cubic interpolation."
    )

    # 2. Arbitrary Timestamp Query & Difference Tables (Lab 6 & Lab 7)
    render_section_heading("2. Interactive Timestamp Query & Difference Tables (Labs 6–7)")
    qs = ctx["query_summary"]
    render_kpi_strip(
        [
            {"label": "Divided Diff (Lab 7)", "value": f"{qs['divided_diff_kmh']:.3f} km/h", "sub": f"at t* = {qs['query_t']:.2f} s", "tone": "cobalt"},
            {"label": "Lagrange (Lab 7)", "value": f"{qs['lagrange_kmh']:.3f} km/h", "sub": "4-point local cubic", "tone": "cobalt"},
            {"label": "Newton Forward (Lab 6)", "value": f"{qs['newton_forward_kmh']:.3f} km/h", "sub": f"window [{qs['local_uniform_window'][0]:.1f}, {qs['local_uniform_window'][1]:.1f}] s", "tone": "primary"},
            {"label": "Newton Backward (Lab 6)", "value": f"{qs['newton_backward_kmh']:.3f} km/h", "sub": "uniform grid cross-check", "tone": "primary"},
        ]
    )

    tab_dd, tab_fwd, tab_bwd = st.tabs(
        [
            "Divided Difference Table (Lab 7)",
            "Forward Difference Δ Table (Lab 6)",
            "Backward Difference ∇ Table (Lab 6)",
        ]
    )
    with tab_dd:
        st.dataframe(ctx["divided_diff_table_df"], width="stretch", hide_index=True)
    with tab_fwd:
        st.dataframe(ctx["forward_table_df"], width="stretch", hide_index=True)
    with tab_bwd:
        st.dataframe(ctx["backward_table_df"], width="stretch", hide_index=True)

    # 3. Instantaneous Acceleration dv/dt Plot (Lab 8)
    render_section_heading("3. Instantaneous Acceleration a(t) = dv/dt (Lab 8)")
    diff_res = ctx["differentiation"]
    render_kpi_strip(
        [
            {"label": "Peak Acceleration", "value": f"{diff_res.metadata['peak_accel']:.2f} m/s²", "sub": "max positive dv/dt", "tone": "volt"},
            {"label": "Peak Deceleration", "value": f"{diff_res.metadata['peak_decel']:.2f} m/s²", "sub": "max braking dv/dt", "tone": "primary"},
            {"label": "Hard-Accel Samples", "value": f"{diff_res.metadata['hard_accel_count']}", "sub": f"a > {DEFAULT_HARD_ACCEL_MS2} m/s²", "tone": "danger"},
            {"label": "Regen Braking Samples", "value": f"{diff_res.metadata['regen_brake_count']}", "sub": f"a < {DEFAULT_REGEN_BRAKE_MS2} m/s²", "tone": "primary"},
        ]
    )

    fig_accel = go.Figure()
    fig_accel.add_trace(
        go.Scatter(
            x=diff_res.t,
            y=diff_res.values,
            mode="lines",
            name=f"Acceleration a(t) (order k={diff_res.order})",
            line=dict(color=DESIGN_TOKENS["cobalt"], width=2.0),
        )
    )
    if diff_res.hard_accel_indices:
        fig_accel.add_trace(
            go.Scatter(
                x=[diff_res.t[i] for i in diff_res.hard_accel_indices],
                y=[diff_res.values[i] for i in diff_res.hard_accel_indices],
                mode="markers",
                name=f"Hard Acceleration (> {DEFAULT_HARD_ACCEL_MS2} m/s²)",
                marker=dict(color=DESIGN_TOKENS["danger"], size=6, symbol="triangle-up"),
            )
        )
    if diff_res.regen_brake_indices:
        fig_accel.add_trace(
            go.Scatter(
                x=[diff_res.t[i] for i in diff_res.regen_brake_indices],
                y=[diff_res.values[i] for i in diff_res.regen_brake_indices],
                mode="markers",
                name=f"Regenerative Braking (< {DEFAULT_REGEN_BRAKE_MS2} m/s²)",
                marker=dict(color=DESIGN_TOKENS["primary"], size=6, symbol="diamond"),
            )
        )
    fig_accel.add_hline(y=DEFAULT_HARD_ACCEL_MS2, line_dash="dash", line_color=DESIGN_TOKENS["danger"], opacity=0.65)
    fig_accel.add_hline(y=DEFAULT_REGEN_BRAKE_MS2, line_dash="dash", line_color=DESIGN_TOKENS["primary"], opacity=0.65)
    fig_accel.add_hline(y=0.0, line_color=DESIGN_TOKENS["border_strong"], opacity=0.45)

    apply_ecoroute_figure_theme(
        fig_accel,
        height=380,
        xaxis_title="Time (s)",
        yaxis_title="Acceleration (m/s²)",
    )
    st.plotly_chart(fig_accel, width="stretch")
    render_chart_caption(
        f"Figure 2.2: Order-{diff_res.order} corrected Newton Forward/Backward acceleration series distinguishing "
        f"{diff_res.metadata['hard_accel_count']} hard-acceleration spikes (red triangles) and "
        f"{diff_res.metadata['regen_brake_count']} regenerative braking events (green diamonds)."
    )

    render_status_banner(
        "Resampling & Differentiation Summary",
        (
            f"Resampled {len(t_raw)} uneven timestamps onto {len(ctx['t_uniform'])} uniform {dt:g} s points "
            f"and evaluated order-{diff_res.order} dv/dt using Forward (leading/interior) and Backward (trailing) Newton formulas."
        ),
        tone="success",
    )
    return ctx
