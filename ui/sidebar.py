"""Persistent EcoRoute Sidebar Navigation & Telemetry Controls (SRS FR-13.1).

Styled as the Anodized Carbon-Spruce Control Rail within EcoRoute's
Volt Paper & Graphite Telemetry design system.
"""

from __future__ import annotations

from typing import Any, Dict, List

from database.db import EcoRouteDB
from physics.ev_model import EVProfile, RuntimeModifiers
from services.csv_loader import (
    TripDataset,
    list_sample_datasets,
    load_drive_cycle_csv,
    load_sample_dataset,
)
from ui.design_system import render_sidebar_brand, render_status_banner

NAV_PAGES: List[str] = [
    "1. Overview & Trip Setup",
    "2. Interpolation & Acceleration (Labs 6–8)",
    "3. Power & Integration (Labs 9–10)",
    "4. SoC ODE & Depletion Roots (Labs 4–5, 11–12)",
    "5. Eco-Speed Optimizer (Lab 13)",
    "6. Multi-Cell LU Pack (Lab 14)",
    "7. Error Lab, Calculus & History (Labs 2–3)",
]


def render_sidebar(db: EcoRouteDB) -> Dict[str, Any]:
    """Render sidebar controls and return active page, profile, dataset, modifiers & solver params."""
    import streamlit as st

    render_sidebar_brand()

    st.sidebar.markdown('<div class="er-rail-section-label">WORKSPACE VIEWS</div>', unsafe_allow_html=True)
    active_page = st.sidebar.radio(
        "Dashboard View",
        options=NAV_PAGES,
        label_visibility="collapsed",
        key="nav_page_radio",
    )

    st.sidebar.markdown('<div class="er-rail-section-label">VEHICLE & DRIVE CYCLE</div>', unsafe_allow_html=True)
    profiles_raw = db.list_ev_profiles()
    profiles = [EVProfile.from_dict(p) for p in profiles_raw]
    profile_names = [p.name for p in profiles]
    selected_name = st.sidebar.selectbox("EV Profile", options=profile_names, key="sb_ev_profile")
    profile = next(p for p in profiles if p.name == selected_name)

    catalog = list_sample_datasets()
    sample_keys = [item["key"] for item in catalog]
    sample_labels = {item["key"]: item["label"] for item in catalog}
    selected_sample = st.sidebar.selectbox(
        "Sample Drive Cycle",
        options=sample_keys,
        index=2 if "mixed_karachi_commute" in sample_keys else 0,
        format_func=lambda k: sample_labels[k],
        key="sb_sample_cycle",
    )

    uploaded = st.sidebar.file_uploader(
        "Upload Custom CSV (time_sec, speed_kmh)",
        type=["csv"],
        key="sb_csv_upload",
    )

    dataset: TripDataset
    if uploaded is not None:
        try:
            dataset = load_drive_cycle_csv(uploaded)
        except ValueError as exc:
            render_status_banner("Uploaded CSV Rejected", str(exc), tone="danger")
            st.stop()
    else:
        dataset = load_sample_dataset(selected_sample)

    st.sidebar.markdown('<div class="er-rail-section-label">SIMULATION PARAMETERS</div>', unsafe_allow_html=True)
    initial_soc = st.sidebar.slider("Initial Battery SoC (%)", 20, 100, 90, 5, key="sb_init_soc")

    with st.sidebar.expander("Live Environmental & Load Overrides", expanded=False):
        payload_kg = st.slider("Payload Mass (kg)", 0, 500, 0, 25, key="sb_payload")
        ac_kw = st.slider(
            "AC / Auxiliary Load (kW)",
            0.0,
            4.0,
            float(profile.ac_power_kw),
            0.1,
            key=f"sb_ac_{profile.name}",
        )
        headwind_kmh = st.slider("Headwind (km/h)", -30, 50, 0, 5, key="sb_wind")
        grade_pct = st.slider("Road Grade (%)", -8.0, 8.0, 0.0, 0.5, key="sb_grade")

    with st.sidebar.expander("Numerical Precision Settings", expanded=False):
        ode_step_h = st.selectbox("Default ODE Step h (s)", options=[1.0, 2.0, 5.0, 10.0, 20.0], index=2, key="sb_ode_h")
        root_tol = st.select_slider(
            "Root Tolerance ε",
            options=[1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8],
            value=1e-6,
            format_func=lambda v: f"{v:.0e}",
            key="sb_root_tol",
        )

    modifiers = RuntimeModifiers(
        payload_kg=float(payload_kg),
        ac_power_kw=float(ac_kw),
        headwind_kmh=float(headwind_kmh),
        grade_pct=float(grade_pct),
    )

    st.sidebar.caption(
        f"GSL-321 Numerical Analysis · BSE-7(A)\n"
        f"{dataset.raw_point_count} raw pts · {dataset.duration_sec:.0f} s"
    )

    return {
        "active_page": active_page,
        "profile": profile,
        "dataset": dataset,
        "modifiers": modifiers,
        "initial_soc_pct": float(initial_soc),
        "ode_step_h": float(ode_step_h),
        "root_tol": float(root_tol),
    }
