"""Persistent Streamlit Sidebar Controls for EcoRoute (Ticket #40 / FR-13.1).

Provides:
- EV vehicle profile selector (built-in presets + saved SQLite custom profiles).
- Custom EV profile creator / deleter (without mutating built-in presets).
- Runtime environmental & load modifiers (AC kW, payload kg, headwind km/h, grade %).
- Drive-cycle source switcher (3 bundled irregular CSVs or custom CSV file upload).
- Global numerical parameters (initial SoC, resampling dt, ODE solver & step h, tolerances).
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import streamlit as st

from database.db import EcoRouteDB
from ecoroute_core.ode import ODE_SOLVER_LABELS
from physics.ev_model import EVProfile, RuntimeModifiers
from services.csv_loader import (
    SAMPLE_DATASET_CATALOG,
    TripDataset,
    load_drive_cycle_csv,
    load_sample_dataset,
)
from services.pipeline import SimulationConfig


def render_sidebar(db: EcoRouteDB) -> Tuple[EVProfile, RuntimeModifiers, TripDataset, SimulationConfig, str]:
    """Render sidebar controls and return active (profile, modifiers, dataset, config, selected_page)."""
    st.sidebar.title("⚡ EcoRoute")
    st.sidebar.caption("GSL-321 Numerical Analysis — EV Battery & Range Predictor")

    pages = [
        "1. Overview & Trip Setup",
        "2. Interpolation & Acceleration (Labs 6–8)",
        "3. Power & Integration (Labs 9–10)",
        "4. Battery SoC ODE & Roots (Labs 4–5, 11–12)",
        "5. Eco-Speed Optimizer (Lab 13)",
        "6. Multi-Cell LU Pack (Lab 14)",
        "7. Error Lab, Run History & Export (Labs 2–3)",
    ]
    selected_page = st.sidebar.radio("Navigation", options=pages, index=0)

    st.sidebar.divider()
    st.sidebar.subheader("1. EV Vehicle Profile")

    profile_rows = db.list_ev_profiles()
    profile_map: Dict[str, EVProfile] = {r["name"]: EVProfile.from_dict(r) for r in profile_rows}
    profile_names = list(profile_map.keys())
    selected_name = st.sidebar.selectbox("Select EV Profile", options=profile_names, index=0)
    active_profile = profile_map[selected_name]

    with st.sidebar.expander("Manage Custom EV Profiles", expanded=False):
        with st.form("create_ev_profile_form", clear_on_submit=True):
            new_name = st.text_input("New Profile Name", placeholder="e.g., MG4 EV Extended")
            c1, c2 = st.columns(2)
            with c1:
                new_cap = st.number_input("Capacity (kWh)", min_value=5.0, max_value=250.0, value=64.0, step=1.0)
                new_cd = st.number_input("Drag Cd", min_value=0.15, max_value=0.60, value=0.27, step=0.01)
                new_crr = st.number_input("Rolling Crr", min_value=0.004, max_value=0.030, value=0.0095, step=0.0005, format="%.4f")
                new_regen = st.number_input("Regen Eff.", min_value=0.0, max_value=0.95, value=0.62, step=0.02)
            with c2:
                new_mass = st.number_input("Mass (kg)", min_value=500.0, max_value=4500.0, value=1685.0, step=10.0)
                new_area = st.number_input("Frontal Area (m²)", min_value=1.0, max_value=5.0, value=2.34, step=0.05)
                new_drive = st.number_input("Drive Eff.", min_value=0.50, max_value=1.00, value=0.89, step=0.01)
                new_ac = st.number_input("Default AC (kW)", min_value=0.0, max_value=10.0, value=1.3, step=0.1)

            if st.form_submit_button("Save Custom Profile", width="stretch"):
                try:
                    db.create_ev_profile(
                        name=new_name,
                        battery_capacity_kwh=new_cap,
                        mass_kg=new_mass,
                        drag_coeff=new_cd,
                        frontal_area_m2=new_area,
                        rolling_resistance=new_crr,
                        drive_efficiency=new_drive,
                        regen_efficiency=new_regen,
                        ac_power_kw=new_ac,
                    )
                    st.success(f"Saved '{new_name}'.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not save profile: {exc}")

        if not active_profile.is_preset and active_profile.profile_id is not None:
            if st.button(f"Delete '{active_profile.name}'", width="stretch"):
                db.delete_ev_profile(active_profile.profile_id)
                st.rerun()

    st.sidebar.subheader("2. Runtime Conditions")
    ac_power_kw = st.sidebar.slider(
        "AC / Auxiliary Load (kW)",
        min_value=0.0,
        max_value=5.0,
        value=float(active_profile.ac_power_kw),
        step=0.1,
    )
    payload_kg = st.sidebar.slider("Passenger & Cargo Payload (kg)", min_value=0, max_value=450, value=75, step=25)
    headwind_kmh = st.sidebar.slider("Headwind (+) / Tailwind (-) (km/h)", min_value=-30, max_value=40, value=0, step=5)
    grade_pct = st.sidebar.slider("Road Grade / Slope (%)", min_value=-8.0, max_value=8.0, value=0.0, step=0.5)

    modifiers = RuntimeModifiers(
        payload_kg=float(payload_kg),
        ac_power_kw=float(ac_power_kw),
        headwind_kmh=float(headwind_kmh),
        grade_pct=float(grade_pct),
    )

    st.sidebar.divider()
    st.sidebar.subheader("3. Drive-Cycle Telemetry (CSV)")
    source_mode = st.sidebar.radio(
        "Telemetry Source",
        options=["Built-In Sample Cycle", "Upload Custom CSV"],
        horizontal=True,
    )

    dataset: TripDataset
    if source_mode == "Upload Custom CSV":
        uploaded = st.sidebar.file_uploader(
            "Upload Irregular CSV (`time_sec, speed_kmh`)",
            type=["csv"],
            help="Must contain >= 4 rows with strictly increasing time_sec and speed_kmh in [0, 300].",
        )
        if uploaded is not None:
            try:
                dataset = load_drive_cycle_csv(uploaded, source_filename=uploaded.name)
                st.sidebar.success(f"Loaded {dataset.raw_point_count} points ({dataset.duration_sec:.0f}s).")
            except Exception as exc:
                st.sidebar.error(f"Invalid CSV: {exc}")
                dataset = load_sample_dataset("mixed_karachi_commute")
        else:
            st.sidebar.info("Awaiting CSV upload — showing Mixed Karachi Commute.")
            dataset = load_sample_dataset("mixed_karachi_commute")
    else:
        sample_keys = list(SAMPLE_DATASET_CATALOG.keys())
        sample_key = st.sidebar.selectbox(
            "Sample Irregular Drive Cycle",
            options=sample_keys,
            index=sample_keys.index("mixed_karachi_commute"),
            format_func=lambda k: SAMPLE_DATASET_CATALOG[k]["label"],
        )
        dataset = load_sample_dataset(sample_key)

    st.sidebar.divider()
    st.sidebar.subheader("4. Global Solver Settings")
    initial_soc = st.sidebar.slider("Initial Battery SoC (%)", min_value=5.0, max_value=100.0, value=85.0, step=1.0)
    dt_resample = st.sidebar.selectbox("Resample Grid Δt (s)", options=[0.5, 1.0, 2.0], index=1)
    ode_method = st.sidebar.selectbox(
        "Primary ODE Solver (Labs 11–12)",
        options=["rk4", "rk3", "rk2", "improved_euler", "euler"],
        format_func=lambda k: ODE_SOLVER_LABELS[k],
    )
    ode_step_h = st.sidebar.select_slider("ODE Step Size h (s)", options=[1.0, 2.0, 5.0, 10.0, 20.0], value=5.0)
    integration_method = st.sidebar.selectbox(
        "Primary Integration Rule (Labs 9–10)",
        options=["simpson_1_3", "simpson_3_8", "trapezoidal"],
        format_func=lambda m: {
            "simpson_1_3": "Simpson's 1/3 Rule",
            "simpson_3_8": "Simpson's 3/8 Rule",
            "trapezoidal": "Trapezoidal Rule",
        }[m],
    )

    config = SimulationConfig(
        initial_soc_pct=float(initial_soc),
        dt_resample=float(dt_resample),
        ode_method=ode_method,
        ode_step_h=float(ode_step_h),
        integration_method=integration_method,
    )

    return active_profile, modifiers, dataset, config, selected_page
