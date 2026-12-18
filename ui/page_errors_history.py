"""Streamlit Dashboard Page 7: Error Analysis, Run History & Report Export (Labs 2-3 & FR-14).

Implements SRS FR-14.1 - FR-14.3 and Ticket #44:
- Automatic plug-in hook for Omer's Labs 2-3 Error Propagation & EVT/IVT/MVT Lab when merged.
- Save current simulation run (trip + telemetry + metrics) into SQLite (ecoroute.db).
- Filterable Simulation Run History comparison table and visual bar chart.
- 1-click download of processed 1-second telemetry CSV and formatted Markdown summary report.
"""

from __future__ import annotations

import importlib
from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import EcoRouteDB
from services.pipeline import (
    SimulationReport,
    export_markdown_report,
    export_telemetry_csv,
    save_simulation_to_db,
)


def render_errors_history_page(db: EcoRouteDB, report: SimulationReport) -> Dict[str, Any]:
    """Render Page 7 (Error Lab Hook + SQLite Simulation Run History & Export)."""
    st.header("Error Analysis, Simulation Run History & Report Export")
    st.caption("Labs 2–3 (Error Propagation & Calculus Theorems) & FR-14 (SQLite Persistence & Exports)")

    # 1. Dynamic plug-in hook for Omer's Labs 2-3 Error Analysis & Calculus Verifier UI
    try:
        err_ui = importlib.import_module("ui.page_errors")
        if hasattr(err_ui, "render_errors_calculus_section"):
            err_ui.render_errors_calculus_section(report)
    except ImportError:
        st.info(
            "Labs 2–3 Error Propagation & EVT/IVT/MVT Interactive Lab is assigned to **@omer9618** "
            "(Tickets #38, #39, #43) and will automatically appear here once merged."
        )

    st.divider()

    # 2. Save Current Run & 1-Click Report Export
    st.subheader("1. Save Simulation Run & Export Reports")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("💾 Save Current Run to SQLite", type="primary", width="stretch"):
            try:
                trip_id, run_id = save_simulation_to_db(db, report)
                st.success(f"Saved Simulation Run #{run_id} (Trip #{trip_id}) to `{db.db_path}`.")
            except Exception as exc:
                st.error(f"Failed to save run: {exc}")

    csv_data = export_telemetry_csv(report)
    md_data = export_markdown_report(report)
    slug = report.profile.name.lower().replace(" ", "_")

    with c2:
        st.download_button(
            label="📥 Download Processed Telemetry (CSV)",
            data=csv_data,
            file_name=f"ecoroute_telemetry_{slug}.csv",
            mime="text/csv",
            width="stretch",
        )
    with c3:
        st.download_button(
            label="📄 Download Benchmark Report (Markdown)",
            data=md_data,
            file_name=f"ecoroute_report_{slug}.md",
            mime="text/markdown",
            width="stretch",
        )

    with st.expander("Preview Generated Markdown Summary Report", expanded=False):
        st.markdown(md_data)

    st.divider()

    # 3. Filterable SQLite Simulation Run History
    st.subheader("2. Saved Simulation Run History (SQLite — `simulation_runs`)")
    profiles = db.list_ev_profiles()
    filter_options = {"All EV Profiles": None}
    for p in profiles:
        filter_options[p["name"]] = p["profile_id"]

    f_col1, f_col2 = st.columns([2, 1])
    with f_col1:
        selected_filter = st.selectbox("Filter History by EV Profile", options=list(filter_options.keys()))
    runs = db.list_simulation_runs(profile_id=filter_options[selected_filter])

    if not runs:
        st.info("No saved runs yet. Click **Save Current Run to SQLite** above to store and compare runs.")
        return {"saved_run_count": 0}

    runs_df = pd.DataFrame(
        [
            {
                "Run ID": r["run_id"],
                "EV Profile": r["profile_name"],
                "Trip": r["trip_name"],
                "ODE": r["ode_method"].upper(),
                "h (s)": r["step_size_h"],
                "Integration": r["integration_method"],
                "Dist (km)": round(r["total_distance_km"], 3),
                "Energy (kWh)": round(r["total_energy_kwh"], 4),
                "Init SoC (%)": round(r["initial_soc_pct"], 1),
                "Final SoC (%)": round(r["final_soc_pct"], 2),
                "Opt Speed (km/h)": round(r["optimal_speed_kmh"], 1),
                "Max Range (km)": round(r["max_range_km"], 1),
                "Timestamp": r["created_at"],
            }
            for r in runs
        ]
    )
    st.dataframe(runs_df, width="stretch", hide_index=True)

    # Multi-Run Comparison Chart
    if len(runs_df) >= 2:
        st.subheader("3. Cross-Run Energy & Max Range Comparison")
        labels = [f"Run #{r['Run ID']} ({r['EV Profile']})" for _, r in runs_df.head(10).iterrows()]
        fig_hist = go.Figure()
        fig_hist.add_trace(
            go.Bar(
                x=labels,
                y=runs_df.head(10)["Max Range (km)"],
                name="Max Range at v* (km)",
                marker_color="#00CC96",
            )
        )
        fig_hist.update_layout(xaxis_title="Saved Run", yaxis_title="Max Range (km)", height=300)
        st.plotly_chart(fig_hist, width="stretch")

    with f_col2:
        del_run_id = st.selectbox("Delete Saved Run", options=[r["run_id"] for r in runs], format_func=lambda i: f"Run #{i}")
        if st.button("🗑️ Delete Selected Run", width="stretch"):
            db.delete_simulation_run(int(del_run_id))
            st.rerun()

    return {"saved_run_count": len(runs)}
