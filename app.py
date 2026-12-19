"""EcoRoute — Electric Vehicle (EV) Battery & Range Predictor Streamlit Application.

Main entry point wiring all 7 dashboard views (SRS FR-13.2), the Volt Paper & Graphite
Telemetry design system, SQLite persistence (ecoroute.db), and from-scratch GSL-321
Labs 2-14 numerical analysis solvers.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from database.db import init_db
from services.pipeline import SimulationConfig, report_to_dict, run_full_simulation
from ui.design_system import inject_design_system
from ui.page_errors_history import render_errors_history_page
from ui.page_integration import render_integration_page
from ui.page_interp_diff import render_interp_diff_page
from ui.page_lu_pack import render_lu_pack_page
from ui.page_ode_roots import render_ode_roots_page
from ui.page_optimizer import render_optimizer_page
from ui.page_overview import render_overview_page
from ui.sidebar import render_sidebar

DB_PATH = Path(__file__).resolve().parent / "ecoroute.db"


def main() -> None:
    st.set_page_config(
        page_title="EcoRoute — EV Battery & Range Predictor",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="auto",
    )
    inject_design_system()

    db = init_db(DB_PATH)
    controls = render_sidebar(db)

    active_page: str = controls["active_page"]
    profile = controls["profile"]
    dataset = controls["dataset"]
    modifiers = controls["modifiers"]

    report = run_full_simulation(
        profile=profile,
        dataset=dataset,
        modifiers=modifiers,
        config=SimulationConfig(
            initial_soc_pct=controls["initial_soc_pct"],
            dt_resample=1.0,
            interp_method="divided_diff",
            diff_order=3,
            ode_step_h=controls["ode_step_h"],
            root_tol=controls["root_tol"],
        ),
    )
    sim = report_to_dict(report)

    if active_page.startswith("1."):
        render_overview_page(sim=sim, db=db)
    elif active_page.startswith("2."):
        render_interp_diff_page(
            t_raw=dataset.time_sec,
            v_raw_kmh=dataset.speed_kmh,
            trip_name=dataset.trip_name,
        )
    elif active_page.startswith("3."):
        render_integration_page(
            profile=profile,
            t_uniform=sim["t_uniform"],
            v_uniform_kmh=sim["v_uniform_kmh"],
            accel_uniform_ms2=sim["differentiation"].values,
            t_raw=dataset.time_sec,
            v_raw_kmh=dataset.speed_kmh,
            modifiers=modifiers,
        )
    elif active_page.startswith("4."):
        render_ode_roots_page(
            profile=profile,
            power=sim["power"],
            initial_soc_pct=controls["initial_soc_pct"],
            ode_step_h=controls["ode_step_h"],
            root_tol=controls["root_tol"],
        )
    elif active_page.startswith("5."):
        render_optimizer_page(profile=profile, modifiers=modifiers)
    elif active_page.startswith("6."):
        render_lu_pack_page(profile=profile, db=db)
    else:
        render_errors_history_page(sim=sim, db=db)


if __name__ == "__main__":
    main()
