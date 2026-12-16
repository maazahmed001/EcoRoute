"""Streamlit Dashboard Page 6: Multi-Cell EV Battery Pack Balancing Solver (Lab 14).

Implements SRS FR-13.2 (Page 6), FR-11.1 - FR-11.4, NFR-05, NFR-06, and Issue #43:
- Interactive n-cell (2 <= n <= 8) EV battery pack balancing network editor with presets.
- Custom raw n x n linear system input mode including zero-pivot and singular matrix demos.
- Doolittle (L_ii = 1) vs. Crout (U_ii = 1) LU decomposition + optional PA=LU pivoting rescue.
- Displays L, U, det(G), G^-1, solved cell node voltages, inter-cell balancing currents,
  balancing thermal power dissipation, and ||Gx - I||_inf residual verification.
- Persists solved pack configurations into SQLite (battery_pack_configs).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from database.db import EcoRouteDB
from ecoroute_core.linalg_lu import SingularityError
from physics.battery_pack import (
    PACK_SCENARIOS,
    BatteryPackSolution,
    make_pack_spec,
    solve_battery_pack,
    solve_custom_linear_system,
)
from physics.ev_model import EVProfile
from ui.design_system import (
    DESIGN_TOKENS,
    apply_ecoroute_figure_theme,
    render_chart_caption,
    render_chip_row,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_semantic_matrix_table,
    render_status_banner,
)


def build_lu_pack_context(
    cell_voltages_v: Sequence[float],
    internal_resistances_ohm: Sequence[float],
    balancing_resistances_ohm: Sequence[float],
    method: str = "doolittle",
    label: str = "Custom Pack",
) -> Dict[str, Any]:
    """Assemble and solve an n-cell battery pack balancing system decoupled from Streamlit."""
    spec = make_pack_spec(
        cell_voltages_v=cell_voltages_v,
        internal_resistances_ohm=internal_resistances_ohm,
        balancing_resistances_ohm=balancing_resistances_ohm,
        label=label,
    )
    sol = solve_battery_pack(spec, method=method, compute_inverse=True)
    other_method = "crout" if method == "doolittle" else "doolittle"
    alt_sol = solve_battery_pack(spec, method=other_method, compute_inverse=True)

    max_diff_methods = max(
        abs(a - b) for a, b in zip(sol.node_voltages_v, alt_sol.node_voltages_v)
    )
    return {
        "solution": sol,
        "alt_solution": alt_sol,
        "max_doolittle_crout_diff": max_diff_methods,
    }


def _parse_matrix_text(text: str) -> List[List[float]]:
    rows: List[List[float]] = []
    for line in text.strip().splitlines():
        clean = line.strip()
        if not clean:
            continue
        parts = [p.strip() for p in clean.replace(";", ",").split(",") if p.strip()]
        rows.append([float(p) for p in parts])
    return rows


def _parse_vector_text(text: str) -> List[float]:
    clean = text.replace("\n", ",").replace(";", ",")
    return [float(p.strip()) for p in clean.split(",") if p.strip()]


def render_lu_pack_page(
    profile: EVProfile,
    db: Optional[EcoRouteDB] = None,
) -> Optional[Dict[str, Any]]:
    """Render Page 6 (Lab 14: Multi-Cell Battery Pack LU Decomposition) in Streamlit."""
    import plotly.graph_objects as go
    import streamlit as st

    render_page_header(
        title="Multi-Cell Battery Pack Balancing Solver",
        subtitle=(
            "Assemble Kirchhoff's nodal conductance network G·V_node = I_src for 2–8 lithium-ion cells and "
            "solve from scratch using Doolittle (L_ii = 1) and Crout (U_ii = 1) LU Decomposition."
        ),
        lab_code="Lab 14",
    )

    with st.expander("Governing Kirchhoff Network & LU Equations (Lab 14)", expanded=False):
        st.latex(
            r"G_{ii} = \frac{1}{R_i} + \frac{1}{R_{b,i-1}} + \frac{1}{R_{b,i}},\qquad "
            r"G_{i,i\pm 1} = -\frac{1}{R_b},\qquad I_{\text{src},i} = \frac{V_i}{R_i}"
        )
        st.latex(
            r"G = LU \implies L\mathbf{y} = \mathbf{I}_{\text{src}},\quad U\mathbf{V}_{\text{node}} = \mathbf{y},\quad "
            r"\det(G) = \prod L_{ii}\prod U_{ii},\quad I_{b,i} = \frac{V_{\text{node},i} - V_{\text{node},i+1}}{R_{b,i}}"
        )

    mode = st.radio(
        "Solver Mode",
        options=["EV n-Cell Balancing Pack (2–8 Cells)", "Custom Raw n×n Matrix Solver (Lab 14 Viva Mode)"],
        horizontal=True,
        key="lu_page_mode",
    )

    if mode.startswith("Custom"):
        _render_custom_matrix_mode()
        return None

    # EV Pack Scenario & Configuration Controls
    c_scen, c_meth, c_ncell = st.columns([1.6, 1.0, 1.0])
    with c_scen:
        scen_key = st.selectbox(
            "Load Pack Scenario",
            options=list(PACK_SCENARIOS.keys()),
            format_func=lambda k: PACK_SCENARIOS[k]["label"],
            key="lu_pack_scenario",
        )
    scen = PACK_SCENARIOS[scen_key]

    with c_meth:
        lu_method = st.selectbox(
            "LU Decomposition Method",
            options=["doolittle", "crout"],
            format_func=lambda m: "Doolittle (L_ii = 1)" if m == "doolittle" else "Crout (U_ii = 1)",
            key="lu_pack_method",
        )

    default_n = len(scen["cell_voltages_v"])
    with c_ncell:
        num_cells = st.slider("Number of Cells (n)", min_value=2, max_value=8, value=default_n, key=f"lu_ncells_{scen_key}")

    # Build editable cell parameter table
    base_v = list(scen["cell_voltages_v"])
    base_r = list(scen["internal_resistances_ohm"])
    base_rb = list(scen["balancing_resistances_ohm"])
    while len(base_v) < num_cells:
        base_v.append(round(4.05 + 0.03 * (len(base_v) % 3), 2))
        base_r.append(0.035)
    while len(base_rb) < num_cells - 1:
        base_rb.append(2.0)

    col_cells, col_rb = st.columns([1.55, 1.0])
    with col_cells:
        st.caption("Edit per-cell Open-Circuit Voltage (V) and Internal Impedance (Ω):")
        cell_df = pd.DataFrame(
            {
                "Cell": [f"Cell {i + 1}" for i in range(num_cells)],
                "OCV V_i (V)": base_v[:num_cells],
                "Internal R_i (Ω)": base_r[:num_cells],
            }
        )
        edited_cells = st.data_editor(
            cell_df,
            disabled=["Cell"],
            hide_index=True,
            width="stretch",
            key=f"lu_cell_editor_{scen_key}_{num_cells}",
        )

    with col_rb:
        st.caption("Inter-cell balancing resistor network R_b (Ω):")
        rb_df = pd.DataFrame(
            {
                "Link": [f"C{i + 1}–C{i + 2}" for i in range(num_cells - 1)],
                "Balancing R_b (Ω)": base_rb[: num_cells - 1],
            }
        )
        edited_rb = st.data_editor(
            rb_df,
            disabled=["Link"],
            hide_index=True,
            width="stretch",
            key=f"lu_rb_editor_{scen_key}_{num_cells}",
        )

    try:
        v_list = [float(x) for x in edited_cells["OCV V_i (V)"].tolist()]
        r_list = [float(x) for x in edited_cells["Internal R_i (Ω)"].tolist()]
        rb_list = [float(x) for x in edited_rb["Balancing R_b (Ω)"].tolist()]
        ctx = build_lu_pack_context(
            cell_voltages_v=v_list,
            internal_resistances_ohm=r_list,
            balancing_resistances_ohm=rb_list,
            method=lu_method,
            label=scen["label"],
        )
    except (ValueError, SingularityError) as exc:
        render_status_banner("Invalid Pack Parameters", str(exc), tone="danger")
        return None

    sol: BatteryPackSolution = ctx["solution"]
    lu = sol.lu_result
    recon_err = lu.metadata.get("reconstruction_error", 0.0)
    inv_err = lu.metadata.get("inverse_residual_norm", 0.0)

    # Verification Chips
    render_chip_row(
        [
            ("Strictly Diagonally Dominant G (Invertible)", "success" if sol.is_diagonally_dominant else "warning"),
            (f"||LU - G||_∞ = {recon_err:.2e}", "success" if recon_err < 1e-10 else "warning"),
            (f"||G·G⁻¹ - I||_∞ = {inv_err:.2e}", "success" if inv_err < 1e-10 else "warning"),
            (f"Doolittle vs Crout Δ = {ctx['max_doolittle_crout_diff']:.2e} V", "info"),
        ]
    )

    # KPI Strip
    render_kpi_strip(
        [
            {"label": "Determinant det(G)", "value": f"{lu.determinant:.4e}", "sub": f"{num_cells}×{num_cells} conductance", "tone": "cobalt"},
            {"label": "Residual ||G·V - I||_∞", "value": f"{lu.residual_norm:.2e}", "sub": "target < 1e-10", "tone": "primary"},
            {"label": "Peak Balancing Current", "value": f"{sol.metadata['max_abs_balancing_current_a'] * 1000.0:.1f} mA", "sub": f"spread {sol.ocv_spread_v * 1000:.0f} → {sol.node_voltage_spread_v * 1000:.0f} mV", "tone": "volt"},
            {"label": "Total Thermal Loss", "value": f"{sol.total_thermal_loss_w * 1000.0:.2f} mW", "sub": f"resistors {sol.total_balancing_power_w * 1000.0:.2f} mW", "tone": "primary"},
        ]
    )

    # Visualizations: Voltages + Balancing Currents
    render_section_heading("1. Cell Node Voltages & Inter-Cell Balancing Currents")
    col_v, col_i = st.columns(2)
    with col_v:
        cell_labels = [f"Cell {i + 1}" for i in range(num_cells)]
        fig_v = go.Figure()
        fig_v.add_trace(
            go.Bar(
                x=cell_labels,
                y=list(sol.spec.cell_voltages_v),
                name="Open-Circuit Voltage V_i (V)",
                marker_color=DESIGN_TOKENS["cobalt"],
            )
        )
        fig_v.add_trace(
            go.Bar(
                x=cell_labels,
                y=sol.node_voltages_v,
                name="Solved Node Voltage V_node (V)",
                marker_color=DESIGN_TOKENS["primary"],
            )
        )
        apply_ecoroute_figure_theme(fig_v, height=360, xaxis_title="Pack Cell", yaxis_title="Voltage (V)")
        y_lo = max(0.0, min(min(sol.spec.cell_voltages_v), min(sol.node_voltages_v)) - 0.12)
        y_hi = max(max(sol.spec.cell_voltages_v), max(sol.node_voltages_v)) + 0.08
        fig_v.update_yaxes(range=[y_lo, y_hi])
        fig_v.update_layout(barmode="group")
        st.plotly_chart(fig_v, width="stretch")
        render_chart_caption("Figure 6.1: Open-circuit cell voltages vs. solved balanced terminal node voltages.")

    with col_i:
        link_labels = [f"C{i + 1}→C{i + 2}" for i in range(num_cells - 1)]
        ib_ma = [c * 1000.0 for c in sol.balancing_currents_a]
        bar_colors = [
            DESIGN_TOKENS["volt"] if c >= 0.0 else DESIGN_TOKENS["cobalt"]
            for c in ib_ma
        ]
        fig_i = go.Figure()
        fig_i.add_trace(
            go.Bar(
                x=link_labels,
                y=ib_ma,
                marker_color=bar_colors,
                text=[f"{c:+.1f} mA" for c in ib_ma],
                textposition="outside",
                name="Balancing Current I_b (mA)",
            )
        )
        fig_i.add_hline(y=0.0, line_color=DESIGN_TOKENS["border_strong"])
        apply_ecoroute_figure_theme(
            fig_i,
            height=360,
            xaxis_title="Inter-Cell Resistor Link",
            yaxis_title="Balancing Current (mA)",
            legend_top=False,
        )
        st.plotly_chart(fig_i, width="stretch")
        render_chart_caption(
            "Figure 6.2: Signed balancing currents flowing from higher-voltage cells into lower-voltage neighbors "
            "(positive = left-to-right, negative = right-to-left)."
        )

    # Factor Matrices L, U, G, G^-1
    render_section_heading("2. LU Factors, Conductance Matrix G & Inverse G⁻¹")
    tab_lu, tab_g, tab_inv, tab_summary = st.tabs(
        ["L and U Factors", "Conductance Matrix G", "Matrix Inverse G⁻¹", "Cell Current & Loss Table"]
    )
    with tab_lu:
        mc1, mc2 = st.columns(2)
        with mc1:
            render_semantic_matrix_table(lu.L, f"Lower-Triangular Factor L ({lu_method.title()})", "L", "C", precision=5)
        with mc2:
            render_semantic_matrix_table(lu.U, f"Upper-Triangular Factor U ({lu_method.title()})", "U", "C", precision=5)
    with tab_g:
        render_semantic_matrix_table(sol.conductance_matrix_g, "Symmetric Tridiagonal Conductance Matrix G (S)", "G", "C", precision=4)
    with tab_inv:
        if lu.inverse is not None:
            render_semantic_matrix_table(lu.inverse, "Impedance / Inverse Matrix G⁻¹ (Ω)", "Z", "C", precision=5)
    with tab_summary:
        detail_df = pd.DataFrame(
            {
                "Cell": [f"Cell {i + 1}" for i in range(num_cells)],
                "OCV V_i (V)": [round(v, 4) for v in sol.spec.cell_voltages_v],
                "Node V_node (V)": [round(v, 5) for v in sol.node_voltages_v],
                "Cell Current I_c (mA)": [round(c * 1000.0, 2) for c in sol.cell_currents_a],
                "Internal Loss (mW)": [round(p * 1000.0, 3) for p in sol.internal_power_loss_w],
            }
        )
        st.dataframe(detail_df, width="stretch", hide_index=True)

    # Persist to SQLite (FR-14.1)
    if db is not None and profile.profile_id is not None:
        if st.button("Save Pack Configuration to SQLite", type="primary", key="save_pack_btn"):
            pack_id = db.create_battery_pack_config(
                profile_id=profile.profile_id,
                num_cells=num_cells,
                lu_method=lu_method,
                matrix_a=sol.conductance_matrix_g,
                vector_b=sol.source_vector_i,
                solution_x=sol.node_voltages_v,
                determinant=float(lu.determinant),
                residual_norm=float(lu.residual_norm),
            )
            render_status_banner(
                "Saved to Database",
                f"Stored {num_cells}-cell {lu_method.title()} LU solution as Pack Record #{pack_id} for {profile.name}.",
                tone="success",
            )

    return ctx


def _render_custom_matrix_mode() -> None:
    """Render arbitrary raw n x n matrix solver with singular and zero-pivot demos."""
    import streamlit as st

    presets = {
        "well_conditioned": {
            "label": "Lab 14 Well-Conditioned 3×3 System",
            "A": "2, -1, -2\n-4, 6, 3\n-4, -2, 8",
            "b": "-1, 13, -6",
        },
        "zero_pivot": {
            "label": "Zero-Pivot Matrix (Requires PA = LU Pivoting)",
            "A": "0, 2, 1\n1, -2, -3\n-1, 1, 2",
            "b": "5, -6, 3",
        },
        "singular": {
            "label": "Singular Matrix (det = 0, Linearly Dependent Rows)",
            "A": "1, 2, 3\n2, 4, 6\n1, 1, 1",
            "b": "6, 12, 3",
        },
    }

    c1, c2, c3 = st.columns([1.6, 1.0, 1.0])
    with c1:
        p_key = st.selectbox(
            "Load Sample Linear System",
            options=list(presets.keys()),
            format_func=lambda k: presets[k]["label"],
            key="custom_lu_preset",
        )
    with c2:
        method = st.selectbox(
            "LU Method",
            options=["doolittle", "crout"],
            format_func=lambda m: "Doolittle (L_ii = 1)" if m == "doolittle" else "Crout (U_ii = 1)",
            key="custom_lu_method",
        )
    with c3:
        pivoting = st.checkbox("Enable Partial Pivoting (PA = LU)", value=False, key="custom_lu_pivot")

    col_a, col_b = st.columns([1.6, 1.0])
    with col_a:
        a_text = st.text_area(
            "Matrix A (comma-separated rows)",
            value=presets[p_key]["A"],
            height=130,
            key=f"custom_a_{p_key}",
        )
    with col_b:
        b_text = st.text_area(
            "Vector b (comma-separated)",
            value=presets[p_key]["b"],
            height=130,
            key=f"custom_b_{p_key}",
        )

    try:
        A = _parse_matrix_text(a_text)
        b = _parse_vector_text(b_text)
        res = solve_custom_linear_system(A, b, method=method, partial_pivoting=pivoting, compute_inverse=True)
    except SingularityError as exc:
        render_status_banner(
            "Singularity / Zero-Pivot Diagnostic",
            f"{exc} Try enabling Partial Pivoting (PA = LU) if the matrix is non-singular with a zero leading pivot.",
            tone="danger",
        )
        return
    except ValueError as exc:
        render_status_banner("Matrix Input Validation Error", str(exc), tone="warning")
        return

    render_kpi_strip(
        [
            {"label": "Determinant det(A)", "value": f"{res.determinant:.6g}", "sub": res.method, "tone": "cobalt"},
            {"label": "Residual ||Ax - b||_∞", "value": f"{res.residual_norm:.2e}", "sub": "target < 1e-10", "tone": "primary"},
            {"label": "||LU - PA||_∞", "value": f"{res.metadata['reconstruction_error']:.2e}", "sub": "factor reconstruction", "tone": "primary"},
            {"label": "||A·A⁻¹ - I||_∞", "value": f"{res.metadata['inverse_residual_norm']:.2e}", "sub": "inverse accuracy", "tone": "volt"},
        ]
    )

    sol_df = pd.DataFrame(
        {"Variable": [f"x_{i + 1}" for i in range(len(res.x or []))], "Solution x": [round(v, 8) for v in (res.x or [])]}
    )
    st.dataframe(sol_df, width="stretch", hide_index=True)

    mc1, mc2 = st.columns(2)
    with mc1:
        render_semantic_matrix_table(res.L, "Lower-Triangular Factor L", "L", "C", precision=5)
    with mc2:
        render_semantic_matrix_table(res.U, "Upper-Triangular Factor U", "U", "C", precision=5)
    if res.inverse is not None:
        render_semantic_matrix_table(res.inverse, "Matrix Inverse A⁻¹", "Inv", "C", precision=5)
