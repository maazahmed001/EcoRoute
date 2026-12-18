"""EcoRoute — Electric Vehicle (EV) Battery & Range Predictor (Main Streamlit Entry Point).

Implements SRS FR-13 and Ticket #40:
- Initializes SQLite database (ecoroute.db) with idempotent built-in EV presets.
- Renders persistent sidebar controls (EV profile, modifiers, CSV drive cycle, solver settings).
- Executes the unified end-to-end numerical pipeline (services/pipeline.py).
- Displays top KPI strip and routes across all 7 SRS dashboard pages cleanly.
"""

from __future__ import annotations

import importlib

import streamlit as st

from database.db import DEFAULT_DB_PATH, EcoRouteDB
from services.pipeline import run_full_simulation
from ui.page_errors_history import render_errors_history_page
from ui.page_integration import render_integration_page
from ui.page_interp_diff import render_interp_diff_page
from ui.page_ode_roots import render_ode_roots_page
from ui.page_optimizer import render_optimizer_page
from ui.page_overview import render_kpi_banner, render_overview_page
from ui.sidebar import render_sidebar


def _get_db() -> EcoRouteDB:
    if "ecoroute_db" not in st.session_state:
        st.session_state["ecoroute_db"] = EcoRouteDB(db_path=DEFAULT_DB_PATH, auto_init=True)
    return st.session_state["ecoroute_db"]


def main() -> None:
    st.set_page_config(
        page_title="EcoRoute — EV Battery & Range Predictor",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    db = _get_db()
    profile, modifiers, dataset, config, selected_page = render_sidebar(db)

    report = run_full_simulation(
        profile=profile,
        dataset=dataset,
        modifiers=modifiers,
        config=config,
    )

    render_kpi_banner(report)
    st.divider()

    if selected_page.startswith("1."):
        render_overview_page(report)
    elif selected_page.startswith("2."):
        render_interp_diff_page(
            t_raw=dataset.time_sec,
            v_raw_kmh=dataset.speed_kmh,
            trip_name=dataset.trip_name,
        )
    elif selected_page.startswith("3."):
        render_integration_page(
            profile=profile,
            t_uniform=report.t_uniform,
            v_uniform_kmh=report.v_uniform_kmh,
            accel_uniform_ms2=report.differentiation.values,
            t_raw=dataset.time_sec,
            v_raw_kmh=dataset.speed_kmh,
            modifiers=modifiers,
        )
    elif selected_page.startswith("4."):
        render_ode_roots_page(report)
    elif selected_page.startswith("5."):
        render_optimizer_page(report)
    elif selected_page.startswith("6."):
        # Dynamic plug-in hook for Omer's Lab 14 Multi-Cell LU Battery Pack view
        try:
            lu_ui = importlib.import_module("ui.page_lu_pack")
            if hasattr(lu_ui, "render_lu_pack_page"):
                lu_ui.render_lu_pack_page(db=db, profile=profile)
            else:
                st.warning("`ui.page_lu_pack` found, but `render_lu_pack_page` is missing.")
        except ImportError:
            st.header("Multi-Cell Battery Pack Balancing Solver (Lab 14 — LU Decomposition)")
            st.info(
                "This page (Doolittle's & Crout's LU Decomposition for n-cell resistor balancing networks) "
                "is assigned to **@omer9618** (Tickets #35–#37, #43) and will load here automatically once merged."
            )
    elif selected_page.startswith("7."):
        render_errors_history_page(db=db, report=report)


if __name__ == "__main__":
    main()
