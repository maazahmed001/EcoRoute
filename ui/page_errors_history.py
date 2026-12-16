"""Streamlit Dashboard Page 7: Error Analysis, Calculus Theorems & Run History (Labs 2-3).

Implements SRS FR-13.2 (Page 7), FR-12.1 - FR-12.3, FR-14, and Issue #43:
- Interactive EV sensor uncertainty sliders (+/-dv speed, +/-dV pack voltage, +/-dE capacity)
  displaying Range +/- Delta_Range confidence interval and variance contribution breakdown.
- Annotated EVT (peak power & peak speed + symbolic Lab 3 polynomial), IVT (0% & 15% SoC
  depletion verification), and MVT (average vs instantaneous trip acceleration + symbolic tangent).
- Round-off error study (integer-arithmetic custom_integer_sqrt vs math.sqrt) and Taylor series
  truncation error decay plot (pi via arctan & exp(x)).
- SQLite Run History viewer (simulation_runs & battery_pack_configs) + CSV/Markdown report export.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from database.db import EcoRouteDB
from ecoroute_core.calculus import (
    discrete_trip_evt,
    discrete_trip_mvt,
    extreme_value_theorem,
    mean_value_theorem,
)
from ecoroute_core.errors import (
    compare_sqrt_rounding_error,
    propagate_ev_range_uncertainty,
    taylor_truncation_study,
)
from services.pipeline import export_summary_markdown, export_telemetry_csv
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


def build_errors_calculus_context(
    sim: Dict[str, Any],
    dv_kmh: float = 1.0,
    dV_volt: float = 2.0,
    dE_kwh: float = 0.5,
    pack_voltage_v: float = 350.0,
    sqrt_digits: int = 4,
    taylor_series: str = "pi_arctan",
    taylor_terms: int = 20,
    symbolic_expr: str = "x**3 - 6*x**2 + 9*x + 2",
    sym_a: float = 0.0,
    sym_b: float = 4.0,
) -> Dict[str, Any]:
    """Compute Lab 2 error metrics & Lab 3 EVT/IVT/MVT artifacts cleanly decoupled from UI."""
    power = sim["power"]
    pm = sim["primary_integration"]
    profile = sim["profile"]
    diff = sim["differentiation"]

    mean_speed = sum(power.speed_kmh) / len(power.speed_kmh) if power.speed_kmh else 1.0
    net_kwh = float(pm["net_energy_kwh"])
    dist_km = float(pm["distance_km"])

    range_unc = None
    unc_error = ""
    if net_kwh > 1e-9 and dist_km > 1e-9 and mean_speed > 1e-9:
        range_unc = propagate_ev_range_uncertainty(
            distance_km=dist_km,
            net_energy_kwh=net_kwh,
            battery_capacity_kwh=profile.battery_capacity_kwh,
            mean_speed_kmh=mean_speed,
            pack_voltage_v=pack_voltage_v,
            dv_kmh=dv_kmh,
            dV_volt=dV_volt,
            dE_kwh=dE_kwh,
            initial_soc_pct=sim["initial_soc_pct"],
        )
    else:
        unc_error = (
            "Range confidence interval requires positive net energy consumption and distance "
            "(current trip has zero or net regenerative energy)."
        )

    evt_power = discrete_trip_evt(power.t, power.p_batt_kw, label="Net Battery Power (kW)")
    evt_speed = discrete_trip_evt(power.t, power.speed_kmh, label="Vehicle Speed (km/h)")
    mvt_trip = discrete_trip_mvt(power.t, power.speed_kmh, diff.values)

    sym_evt = extreme_value_theorem(symbolic_expr, sym_a, sym_b)
    sym_mvt = mean_value_theorem(symbolic_expr, sym_a, sym_b)

    sqrt_rows = compare_sqrt_rounding_error(precision_digits=sqrt_digits)
    taylor = taylor_truncation_study(series=taylor_series, x=1.0, max_terms=taylor_terms)

    return {
        "range_uncertainty": range_unc,
        "uncertainty_error": unc_error,
        "evt_power": evt_power,
        "evt_speed": evt_speed,
        "mvt_trip": mvt_trip,
        "sym_evt": sym_evt,
        "sym_mvt": sym_mvt,
        "sqrt_df": pd.DataFrame(sqrt_rows),
        "taylor": taylor,
        "taylor_df": pd.DataFrame(taylor["rows"]),
    }


def render_errors_history_page(
    sim: Dict[str, Any],
    db: Optional[EcoRouteDB] = None,
) -> Dict[str, Any]:
    """Render Page 7 (Labs 2-3: Error Propagation, EVT/IVT/MVT, History & Export)."""
    import plotly.graph_objects as go
    import streamlit as st

    profile = sim["profile"]
    ds = sim["dataset"]
    power = sim["power"]
    diff = sim["differentiation"]

    render_page_header(
        title="Error Analysis, Calculus Theorems & Run History",
        subtitle=(
            f"Active run: {profile.name} on {ds.trip_name}. Propagate EV sensor tolerances into range bounds, "
            "verify EVT/IVT/MVT theorems, study round-off vs. truncation error, and export persisted reports."
        ),
        lab_code="Labs 2–3 & Export",
    )

    with st.expander("Governing Error Propagation & Calculus Theorem Formulas (Labs 2–3)", expanded=False):
        st.latex(
            r"\Delta R_{\pm} = \sqrt{(\Delta A)^2 + (\Delta B)^2},\qquad "
            r"\frac{\Delta R_{\text{range}}}{R} = \sqrt{\left(\frac{\Delta v}{\bar{v}}\right)^2 "
            r"+ \left(\frac{\Delta V}{V_{\text{pack}}}\right)^2 + \left(\frac{\Delta E}{E_{\text{cap}}}\right)^2}"
        )
        st.latex(
            r"\text{EVT: } f'(x)=0 \cup \{a,b\},\qquad "
            r"\text{IVT: } f(a)\cdot f(b) < 0,\qquad "
            r"\text{MVT: } f'(c) = \frac{f(b)-f(a)}{b-a}"
        )

    # ------------------------------------------------------------------
    # 1. Sensor Uncertainty Propagation (Lab 2, FR-12.2)
    # ------------------------------------------------------------------
    render_section_heading("1. EV Sensor Uncertainty Propagation (Lab 2)")
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        dv_kmh = st.slider("Speed Sensor ±Δv (km/h)", 0.0, 5.0, 1.0, 0.1, key="err_dv")
    with s2:
        dV_volt = st.slider("Pack Voltage ±ΔV (V)", 0.0, 15.0, 2.5, 0.5, key="err_dV")
    with s3:
        dE_kwh = st.slider("Capacity Tolerance ±ΔE (kWh)", 0.0, 3.0, 0.5, 0.1, key="err_dE")
    with s4:
        v_pack = st.number_input("Nominal Pack Voltage (V)", min_value=100.0, max_value=900.0, value=350.0, step=10.0, key="err_vpack")

    # Controls for Lab 2 round-off/truncation & Lab 3 symbolic demo (kept close to their sections via defaults)
    sqrt_digits = int(st.session_state.get("lab2_sqrt_digits", 4))
    taylor_series = str(st.session_state.get("lab2_taylor_series", "pi_arctan"))
    taylor_terms = int(st.session_state.get("lab2_taylor_terms", 20))
    sym_expr = str(st.session_state.get("lab3_sym_expr", "x**3 - 6*x**2 + 9*x + 2"))
    sym_a = float(st.session_state.get("lab3_sym_a", 0.0))
    sym_b = float(st.session_state.get("lab3_sym_b", 4.0))

    try:
        ctx = build_errors_calculus_context(
            sim=sim,
            dv_kmh=float(dv_kmh),
            dV_volt=float(dV_volt),
            dE_kwh=float(dE_kwh),
            pack_voltage_v=float(v_pack),
            sqrt_digits=sqrt_digits,
            taylor_series=taylor_series,
            taylor_terms=taylor_terms,
            symbolic_expr=sym_expr,
            sym_a=sym_a,
            sym_b=sym_b,
        )
    except ValueError as exc:
        render_status_banner("Symbolic / Error Parameter Issue", str(exc), tone="warning")
        ctx = build_errors_calculus_context(sim=sim, dv_kmh=float(dv_kmh), dV_volt=float(dV_volt), dE_kwh=float(dE_kwh), pack_voltage_v=float(v_pack))

    unc = ctx["range_uncertainty"]
    if unc is not None:
        shares = {
            "Speed sensor (±Δv)": unc.speed_variance_share_pct,
            "Pack voltage (±ΔV)": unc.voltage_variance_share_pct,
            "Capacity (±ΔE)": unc.capacity_variance_share_pct,
        }
        dominant = max(shares.items(), key=lambda kv: kv[1])
        render_kpi_strip(
            [
                {"label": "Nominal Remaining Range", "value": f"{unc.nominal_range_km:.1f} km", "sub": f"at {sim['initial_soc_pct']:.0f}% initial SoC", "tone": "primary"},
                {"label": "Confidence Band (±ΔR)", "value": f"±{unc.delta_range_km:.2f} km", "sub": f"[{unc.range_low_km:.1f}, {unc.range_high_km:.1f}] km", "tone": "volt"},
                {"label": "Combined Rel. Error", "value": f"{unc.relative_uncertainty_pct:.2f}%", "sub": f"energy ±{unc.energy_uncertainty_kwh:.4f} kWh", "tone": "cobalt"},
                {"label": "Dominant Error Source", "value": f"{dominant[1]:.0f}%", "sub": dominant[0], "tone": "volt"},
            ]
        )

        col_ci, col_var = st.columns([1.35, 1.0])
        with col_ci:
            fig_ci = go.Figure()
            fig_ci.add_trace(
                go.Bar(
                    y=["Predicted Range"],
                    x=[unc.nominal_range_km],
                    orientation="h",
                    marker_color=DESIGN_TOKENS["primary"],
                    error_x=dict(
                        type="data",
                        array=[unc.delta_range_km],
                        visible=True,
                        color=DESIGN_TOKENS["volt"],
                        thickness=3,
                        width=10,
                    ),
                    text=[f"{unc.nominal_range_km:.1f} ± {unc.delta_range_km:.2f} km"],
                    textposition="inside",
                    insidetextanchor="middle",
                    textfont=dict(color="#FFFFFF", family="IBM Plex Mono, monospace", size=13),
                    name="Range Confidence Band",
                )
            )
            apply_ecoroute_figure_theme(
                fig_ci,
                height=240,
                xaxis_title="Projected Driving Range (km)",
                yaxis_title="",
                legend_top=False,
            )
            fig_ci.update_xaxes(range=[0, unc.range_high_km * 1.15])
            st.plotly_chart(fig_ci, width="stretch")
            render_chart_caption(
                f"Figure 7.1: Quadrature-propagated range interval [{unc.range_low_km:.1f} km, {unc.range_high_km:.1f} km] "
                f"combining speed ({unc.speed_rel_pct:.2f}%), voltage ({unc.voltage_rel_pct:.2f}%), and capacity ({unc.capacity_rel_pct:.2f}%) tolerances."
            )

        with col_var:
            fig_var = go.Figure()
            fig_var.add_trace(
                go.Bar(
                    x=["Speed ±Δv", "Voltage ±ΔV", "Capacity ±ΔE"],
                    y=[
                        unc.speed_variance_share_pct,
                        unc.voltage_variance_share_pct,
                        unc.capacity_variance_share_pct,
                    ],
                    marker_color=[
                        DESIGN_TOKENS["cobalt"],
                        DESIGN_TOKENS["volt"],
                        DESIGN_TOKENS["primary"],
                    ],
                    text=[
                        f"{unc.speed_variance_share_pct:.1f}%",
                        f"{unc.voltage_variance_share_pct:.1f}%",
                        f"{unc.capacity_variance_share_pct:.1f}%",
                    ],
                    textposition="outside",
                    name="Variance Share (%)",
                )
            )
            apply_ecoroute_figure_theme(
                fig_var,
                height=240,
                xaxis_title="Sensor Uncertainty Term",
                yaxis_title="Share of Total Variance (%)",
                legend_top=False,
            )
            fig_var.update_yaxes(range=[0, 115])
            st.plotly_chart(fig_var, width="stretch")
            render_chart_caption("Figure 7.2: Fractional variance share identifying which sensor tolerance dominates range uncertainty.")
    else:
        render_status_banner("Range Uncertainty Unavailable", ctx["uncertainty_error"], tone="warning")

    # ------------------------------------------------------------------
    # 2. Calculus Theorems Verifier: EVT, MVT, IVT (Lab 3, FR-12.3)
    # ------------------------------------------------------------------
    render_section_heading("2. Calculus Theorems Verifier — EVT, MVT & IVT (Lab 3)")
    tab_evt, tab_mvt, tab_ivt = st.tabs(
        ["Extreme Value Theorem (EVT)", "Mean Value Theorem (MVT)", "Intermediate Value Theorem (IVT)"]
    )

    with tab_evt:
        ep = ctx["evt_power"]
        es = ctx["evt_speed"]
        render_kpi_strip(
            [
                {"label": "Peak Traction Power (EVT Max)", "value": f"{ep['max_value']:.2f} kW", "sub": f"at t = {ep['max_time_sec']:.1f} s", "tone": "danger"},
                {"label": "Peak Regen Power (EVT Min)", "value": f"{ep['min_value']:.2f} kW", "sub": f"at t = {ep['min_time_sec']:.1f} s", "tone": "primary"},
                {"label": "Peak Trip Speed (EVT Max)", "value": f"{es['max_value']:.1f} km/h", "sub": f"at t = {es['max_time_sec']:.1f} s", "tone": "cobalt"},
                {"label": "Min Trip Speed (EVT Min)", "value": f"{es['min_value']:.1f} km/h", "sub": f"at t = {es['min_time_sec']:.1f} s", "tone": "volt"},
            ]
        )

        fig_evt = go.Figure()
        fig_evt.add_trace(
            go.Scatter(
                x=power.t,
                y=power.p_batt_kw,
                mode="lines",
                name="Net Battery Power P(t) (kW)",
                line=dict(color=DESIGN_TOKENS["cobalt"], width=2.0),
            )
        )
        fig_evt.add_trace(
            go.Scatter(
                x=[ep["max_time_sec"]],
                y=[ep["max_value"]],
                mode="markers+text",
                name="EVT Global Max Power",
                text=[f"Max {ep['max_value']:.1f} kW @ {ep['max_time_sec']:.0f}s"],
                textposition="top center",
                marker=dict(color=DESIGN_TOKENS["danger"], size=11, symbol="triangle-up"),
            )
        )
        fig_evt.add_trace(
            go.Scatter(
                x=[ep["min_time_sec"]],
                y=[ep["min_value"]],
                mode="markers+text",
                name="EVT Global Min Power",
                text=[f"Min {ep['min_value']:.1f} kW @ {ep['min_time_sec']:.0f}s"],
                textposition="bottom center",
                marker=dict(color=DESIGN_TOKENS["primary"], size=11, symbol="diamond"),
            )
        )
        apply_ecoroute_figure_theme(fig_evt, height=360, xaxis_title="Time (s)", yaxis_title="Battery Power (kW)")
        st.plotly_chart(fig_evt, width="stretch")
        render_chart_caption("Figure 7.3: Annotated discrete EVT global power maximum (peak traction) and global minimum (peak regen).")

        with st.expander("Symbolic Lab 3 EVT Verification (SymPy f'(x) = 0 + Endpoints)", expanded=False):
            c_e1, c_e2, c_e3 = st.columns([2.0, 1.0, 1.0])
            with c_e1:
                st.text_input("Symbolic f(x)", value=sym_expr, key="lab3_sym_expr")
            with c_e2:
                st.number_input("Interval start a", value=sym_a, step=0.5, key="lab3_sym_a")
            with c_e3:
                st.number_input("Interval end b", value=sym_b, step=0.5, key="lab3_sym_b")
            se = ctx["sym_evt"]
            render_status_banner(
                f"Symbolic EVT on [{se.interval[0]:g}, {se.interval[1]:g}]",
                (
                    f"f'(x) = {se.derivative_str}. Global Min = {se.min_value:.4f} at x = {se.min_x:.4f}; "
                    f"Global Max = {se.max_value:.4f} at x = {se.max_x:.4f} ({len(se.critical_points)} interior critical point(s))."
                ),
                tone="success",
            )

    with tab_mvt:
        mt = ctx["mvt_trip"]
        render_kpi_strip(
            [
                {"label": "Average Trip Accel (Secant)", "value": f"{mt['avg_accel_ms2']:+.4f} m/s²", "sub": f"(v_end − v_0) / Δt", "tone": "cobalt"},
                {"label": "Primary MVT Timestamp c*", "value": f"{mt['primary_c_sec']:.2f} s", "sub": f"{len(mt['crossing_times_sec'])} crossing(s) found", "tone": "primary"},
                {"label": "Closest Sample a(t)", "value": f"{mt['closest_sample_accel_ms2']:+.4f} m/s²", "sub": f"at t = {mt['closest_sample_time_sec']:.1f} s", "tone": "volt"},
            ]
        )

        fig_mvt = go.Figure()
        fig_mvt.add_trace(
            go.Scatter(
                x=diff.t,
                y=diff.values,
                mode="lines",
                name="Instantaneous Acceleration a(t) (m/s²)",
                line=dict(color=DESIGN_TOKENS["cobalt"], width=1.9),
            )
        )
        fig_mvt.add_hline(
            y=mt["avg_accel_ms2"],
            line_dash="dash",
            line_color=DESIGN_TOKENS["volt"],
            annotation_text=f"Mean Secant Slope a_avg = {mt['avg_accel_ms2']:+.4f} m/s²",
            annotation_position="top right",
        )
        if mt["crossing_times_sec"]:
            sample_crossings = mt["crossing_times_sec"][:12]
            fig_mvt.add_trace(
                go.Scatter(
                    x=sample_crossings,
                    y=[mt["avg_accel_ms2"]] * len(sample_crossings),
                    mode="markers",
                    name="MVT Points c* where a(c*) = a_avg",
                    marker=dict(color=DESIGN_TOKENS["primary"], size=9, symbol="circle-open", line=dict(width=2.5)),
                )
            )
        apply_ecoroute_figure_theme(fig_mvt, height=360, xaxis_title="Time (s)", yaxis_title="Acceleration (m/s²)")
        st.plotly_chart(fig_mvt, width="stretch")
        render_chart_caption(
            f"Figure 7.4: Mean Value Theorem verification showing instantaneous acceleration crossing the trip-average "
            f"secant slope ({mt['avg_accel_ms2']:+.4f} m/s²) at {len(mt['crossing_times_sec'])} timestamp(s)."
        )

        sm = ctx["sym_mvt"]
        render_status_banner("Symbolic MVT Cross-Check", sm.message, tone="info")

    with tab_ivt:
        ivt0 = sim["roots_empty"]["ivt"]
        ivt15 = sim["roots_reserve_15"]["ivt"]
        chips = []
        if ivt0 is not None:
            chips.append(("0% Empty SoC IVT Guaranteed" if ivt0.root_guaranteed else "0% Empty SoC Not Bracketed", "success" if ivt0.root_guaranteed else "warning"))
        if ivt15 is not None:
            chips.append(("15% Reserve SoC IVT Guaranteed" if ivt15.root_guaranteed else "15% Reserve SoC Not Bracketed", "success" if ivt15.root_guaranteed else "warning"))
        render_chip_row(chips)
        if ivt0 is not None:
            render_status_banner("0% Depletion IVT Check", ivt0.message, tone="success" if ivt0.root_guaranteed else "warning")
        if ivt15 is not None:
            render_status_banner("15% Charging Reserve IVT Check", ivt15.message, tone="success" if ivt15.root_guaranteed else "warning")

    # ------------------------------------------------------------------
    # 3. Round-Off & Taylor Truncation Error Lab (Lab 2, FR-12.1)
    # ------------------------------------------------------------------
    render_section_heading("3. Round-Off vs. Truncation Error Benchmarks (Lab 2)")
    col_ro, col_tr = st.columns(2)

    with col_ro:
        st.markdown("**Integer-Arithmetic `custom_integer_sqrt` vs. IEEE-754 `math.sqrt`**")
        new_digits = st.slider("Decimal Precision Digits (Scaled Integer Sqrt)", 1, 8, sqrt_digits, key="lab2_sqrt_digits")
        sqrt_df = pd.DataFrame(compare_sqrt_rounding_error(precision_digits=int(new_digits)))
        st.dataframe(
            sqrt_df[["x", "math_sqrt", "custom_int_sqrt", "abs_error", "rel_error_pct"]].rename(
                columns={
                    "x": "x",
                    "math_sqrt": "math.sqrt(x)",
                    "custom_int_sqrt": "Integer Sqrt",
                    "abs_error": "Abs Error",
                    "rel_error_pct": "Rel Error (%)",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    with col_tr:
        st.markdown("**Taylor Series Truncation Error Decay**")
        tc1, tc2 = st.columns(2)
        with tc1:
            t_series = st.selectbox(
                "Series",
                options=["pi_arctan", "pi_machin", "exp"],
                format_func=lambda s: {
                    "pi_arctan": "Leibniz arctan(1) → π",
                    "pi_machin": "Machin arctan → π",
                    "exp": "Maclaurin exp(1)",
                }[s],
                key="lab2_taylor_series",
            )
        with tc2:
            t_terms = st.slider("Number of Terms N", 5, 50, taylor_terms, key="lab2_taylor_terms")

        t_study = taylor_truncation_study(series=t_series, x=1.0, max_terms=int(t_terms))
        t_rows = t_study["rows"]
        fig_tr = go.Figure()
        fig_tr.add_trace(
            go.Scatter(
                x=[r["terms"] for r in t_rows],
                y=[max(r["abs_error"], 1e-16) for r in t_rows],
                mode="lines+markers",
                name=t_study["label"],
                line=dict(color=DESIGN_TOKENS["primary"], width=2.2),
                marker=dict(size=5),
            )
        )
        apply_ecoroute_figure_theme(
            fig_tr,
            height=300,
            xaxis_title="Terms Included (N)",
            yaxis_title="Absolute Truncation Error (log)",
            legend_top=False,
        )
        fig_tr.update_yaxes(type="log")
        st.plotly_chart(fig_tr, width="stretch")
        render_chart_caption(
            f"Figure 7.5: {t_study['label']} after {t_terms} terms yields {t_study['final_approx']:.8f} "
            f"(abs error {t_study['final_abs_error']:.3e})."
        )

    # ------------------------------------------------------------------
    # 4. SQLite Persistence, Run History & Report Export (FR-14)
    # ------------------------------------------------------------------
    render_section_heading("4. Simulation Run History & Report Export")
    b1, b2, b3 = st.columns(3)
    with b1:
        if db is not None and profile.profile_id is not None:
            if st.button("Save Current Simulation to SQLite", type="primary", key="save_sim_run_btn"):
                trip_id = db.create_driving_trip(
                    profile_id=profile.profile_id,
                    trip_name=ds.trip_name,
                    source_filename=ds.source_filename,
                    raw_point_count=ds.raw_point_count,
                    duration_sec=ds.duration_sec,
                )
                db.insert_telemetry_points(trip_id, ds.to_telemetry_records())
                pm = sim["primary_integration"]
                eco = sim["eco_optimization"]
                rk4 = sim["rk4_result"]
                run_id = db.create_simulation_run(
                    trip_id=trip_id,
                    interpolation_method=sim["interp_method"],
                    integration_method="simpson_1_3",
                    ode_method="rk4",
                    root_method="newton_raphson",
                    step_size_h=sim["ode_step_h"],
                    total_distance_km=pm["distance_km"],
                    total_energy_kwh=pm["net_energy_kwh"],
                    initial_soc_pct=sim["initial_soc_pct"],
                    final_soc_pct=rk4.y[-1],
                    depletion_time_sec=sim["roots_empty"]["consensus_time_sec"],
                    optimal_speed_kmh=eco["optimal_speed_kmh"],
                    max_range_km=eco["max_range_km"],
                    propagated_error_pct=unc.relative_uncertainty_pct if unc is not None else 0.0,
                )
                render_status_banner("Simulation Run Saved", f"Stored Run #{run_id} (Trip #{trip_id}) in ecoroute.db.", tone="success")

    with b2:
        st.download_button(
            label="Download Processed 1s Telemetry (CSV)",
            data=export_telemetry_csv(sim),
            file_name=f"ecoroute_telemetry_{ds.source_filename}",
            mime="text/csv",
            key="dl_telemetry_csv",
        )

    with b3:
        st.download_button(
            label="Download Benchmark Summary (Markdown)",
            data=export_summary_markdown(sim),
            file_name="ecoroute_simulation_report.md",
            mime="text/markdown",
            key="dl_summary_md",
        )

    if db is not None:
        runs = db.list_simulation_runs()
        packs = db.list_battery_pack_configs()
        tab_runs, tab_packs = st.tabs([f"Saved Simulation Runs ({len(runs)})", f"Saved LU Pack Solutions ({len(packs)})"])
        with tab_runs:
            if runs:
                runs_df = pd.DataFrame(runs)[
                    [
                        "run_id",
                        "profile_name",
                        "trip_name",
                        "total_distance_km",
                        "total_energy_kwh",
                        "initial_soc_pct",
                        "final_soc_pct",
                        "optimal_speed_kmh",
                        "max_range_km",
                        "propagated_error_pct",
                        "created_at",
                    ]
                ]
                st.dataframe(runs_df, width="stretch", hide_index=True)
            else:
                st.caption("No simulation runs saved yet. Click 'Save Current Simulation to SQLite' above to archive this run.")
        with tab_packs:
            if packs:
                packs_df = pd.DataFrame(packs)[
                    ["pack_id", "profile_id", "num_cells", "lu_method", "determinant", "residual_norm", "created_at"]
                ]
                st.dataframe(packs_df, width="stretch", hide_index=True)
            else:
                st.caption("No multi-cell LU pack solutions saved yet. Save one from Page 6 (Multi-Cell LU Pack).")

    return ctx
