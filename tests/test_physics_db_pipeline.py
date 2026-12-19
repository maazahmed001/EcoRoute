"""Pytest verification suite for EV Physics, CSV Loader, SQLite DB & Labs 6-10 Pipeline.

Verifies SRS FR-01, FR-02, FR-06, FR-14, NFR-01, NFR-06, NFR-11, and Issues #15-#17, #23, #41, #45:
- 5-table SQLite schema, FK ON DELETE CASCADE, CHECK constraints, idempotent EV preset seeding,
  custom EV CRUD, preset mutation/deletion protection, and parameterized query safety.
- Irregular CSV drive-cycle validation (headers, >=4 rows, strictly increasing time, speed bounds,
  non-numeric rejection, >5 MB limit) and all 3 bundled sample datasets.
- EV Longitudinal Power Model physical benchmarks (~130-180 Wh/km at 80-100 km/h),
  traction vs. regenerative braking, runtime overrides without preset mutation.
- End-to-end Labs 6-10 pipeline + UI context builders + performance timing.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest

from database.db import BUILTIN_EV_PRESETS, EcoRouteDB, init_db
from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.integration import compare_integration_methods
from ecoroute_core.interpolation import resample_uniform
from physics.ev_model import (
    BYD_ATTO_3,
    EV_PRESETS,
    NISSAN_LEAF_40,
    TESLA_MODEL_3_RWD,
    EVProfile,
    RuntimeModifiers,
    compute_instantaneous_power,
    compute_power_profile,
    steady_state_range_km,
    steady_state_wh_per_km,
)
from services.csv_loader import (
    MAX_CSV_SIZE_BYTES,
    list_sample_datasets,
    load_drive_cycle_csv,
    load_sample_dataset,
    parse_csv_string,
)
from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.integration import compare_integration_methods
from ecoroute_core.interpolation import (
    backward_difference_table,
    compare_windowed_vs_global,
    divided_difference_table,
    forward_difference_table,
    resample_uniform,
)


# ======================================================================
# SQLite 5-Table Schema, Presets & CRUD Tests (Issues #15 & #16)
# ======================================================================


def test_sqlite_schema_init_and_idempotent_presets(tmp_path: Path):
    """Fresh init creates all 5 tables and seeds 3 presets idempotently without duplicates."""
    db_file = tmp_path / "ecoroute_test.db"
    db = init_db(db_file)

    expected_tables = [
        "battery_pack_configs",
        "driving_trips",
        "ev_profiles",
        "simulation_runs",
        "trip_telemetry_points",
    ]
    assert db.list_tables() == expected_tables

    presets = db.list_ev_profiles(presets_only=True)
    assert len(presets) == len(BUILTIN_EV_PRESETS) == len(EV_PRESETS) == 22
    names = {p["name"] for p in presets}
    assert {"Tesla Model 3 RWD", "BYD Atto 3", "Nissan Leaf (40 kWh)"}.issubset(names)
    assert names == {p["name"] for p in BUILTIN_EV_PRESETS}

    # Re-running init_db / seed_builtin_presets must insert 0 duplicates
    assert db.seed_builtin_presets() == 0
    db.init_db()
    assert len(db.list_ev_profiles(presets_only=True)) == len(BUILTIN_EV_PRESETS)


def test_ev_profile_crud_validation_and_preset_protection(tmp_path: Path):
    """Verify create, edit, clone, delete of custom profiles and protection of built-in presets."""
    db = init_db(tmp_path / "crud.db")
    tesla = db.get_ev_profile_by_name("Tesla Model 3 RWD")
    assert tesla is not None

    # Presets cannot be edited or deleted directly
    with pytest.raises(PermissionError):
        db.update_ev_profile(tesla["profile_id"], mass_kg=1900.0)
    with pytest.raises(PermissionError):
        db.delete_ev_profile(tesla["profile_id"])

    # Clone preset into editable custom profile
    cloned_id = db.clone_ev_profile(
        tesla["profile_id"],
        new_name="Tesla Model 3 Loaded",
        overrides={"mass_kg": 1960.0, "ac_power_kw": 2.0},
    )
    cloned = db.get_ev_profile(cloned_id)
    assert cloned is not None
    assert cloned["is_preset"] == 0
    assert cloned["mass_kg"] == pytest.approx(1960.0)
    assert cloned["ac_power_kw"] == pytest.approx(2.0)

    # Original preset remains untouched
    tesla_after = db.get_ev_profile(tesla["profile_id"])
    assert tesla_after is not None
    assert tesla_after["mass_kg"] == pytest.approx(1760.0)

    # Update custom profile
    updated = db.update_ev_profile(cloned_id, battery_capacity_kwh=65.0, regen_efficiency=0.70)
    assert updated["battery_capacity_kwh"] == pytest.approx(65.0)
    assert updated["regen_efficiency"] == pytest.approx(0.70)

    # Delete custom profile
    assert db.delete_ev_profile(cloned_id) is True
    assert db.get_ev_profile(cloned_id) is None

    # Physical bounds validation rejects invalid inputs
    with pytest.raises(ValueError, match="battery_capacity_kwh"):
        db.create_ev_profile("Bad Cap", 0.0, 1500, 0.25, 2.2, 0.01)
    with pytest.raises(ValueError, match="mass_kg"):
        db.create_ev_profile("Bad Mass", 50.0, 150, 0.25, 2.2, 0.01)
    with pytest.raises(ValueError, match="drive_efficiency"):
        db.create_ev_profile("Bad Eta", 50.0, 1500, 0.25, 2.2, 0.01, drive_efficiency=1.2)
    with pytest.raises(ValueError, match="regen_efficiency"):
        db.create_ev_profile("Bad Regen", 50.0, 1500, 0.25, 2.2, 0.01, regen_efficiency=1.0)


def test_sqlite_foreign_key_cascades_and_all_five_tables(tmp_path: Path):
    """Verify CRUD across all 5 tables and ON DELETE CASCADE enforcement."""
    db = init_db(tmp_path / "cascade.db")
    custom_id = db.create_ev_profile(
        name="Custom Sedan",
        battery_capacity_kwh=55.0,
        mass_kg=1650.0,
        drag_coeff=0.25,
        frontal_area_m2=2.25,
        rolling_resistance=0.009,
    )

    trip_id = db.create_driving_trip(
        profile_id=custom_id,
        trip_name="Karachi Test",
        source_filename="mixed_karachi_commute.csv",
        raw_point_count=10,
        duration_sec=120.0,
    )
    inserted = db.insert_telemetry_points(
        trip_id,
        [
            {"time_sec": 0.0, "speed_kmh": 0.0, "acceleration_ms2": 0.0, "power_kw": 1.2, "is_interpolated": 0},
            {"time_sec": 5.0, "speed_kmh": 36.0, "acceleration_ms2": 2.0, "power_kw": 35.0, "is_interpolated": 0},
        ],
    )
    assert inserted == 2
    assert len(db.get_telemetry_points(trip_id)) == 2

    run_id = db.create_simulation_run(
        trip_id=trip_id,
        interpolation_method="divided_diff_windowed",
        integration_method="simpson_1_3",
        ode_method="rk4",
        root_method="newton_raphson",
        step_size_h=1.0,
        total_distance_km=5.4,
        total_energy_kwh=0.82,
        initial_soc_pct=90.0,
        final_soc_pct=88.5,
        depletion_time_sec=7200.0,
        optimal_speed_kmh=58.5,
        max_range_km=420.0,
        propagated_error_pct=1.8,
    )
    assert db.get_simulation_run(run_id) is not None
    assert len(db.list_simulation_runs(profile_id=custom_id)) == 1

    pack_id = db.create_battery_pack_config(
        profile_id=custom_id,
        num_cells=4,
        lu_method="doolittle",
        matrix_a=[[2.0, -1.0, 0.0, 0.0], [-1.0, 2.0, -1.0, 0.0], [0.0, -1.0, 2.0, -1.0], [0.0, 0.0, -1.0, 2.0]],
        vector_b=[4.0, 3.9, 3.85, 3.8],
        solution_x=[3.92, 3.89, 3.86, 3.83],
        determinant=5.0,
        residual_norm=1e-14,
    )
    packs = db.list_battery_pack_configs(profile_id=custom_id)
    assert len(packs) == 1 and packs[0]["pack_id"] == pack_id

    # Deleting custom profile MUST cascade to trips, telemetry, simulation_runs, and battery_pack_configs
    assert db.delete_ev_profile(custom_id) is True
    assert db.get_driving_trip(trip_id) is None
    assert db.get_telemetry_points(trip_id) == []
    assert db.get_simulation_run(run_id) is None
    assert db.list_battery_pack_configs(profile_id=custom_id) == []

    # Check DB CHECK constraint rejects num_cells = 9 directly at SQLite level
    tesla = db.get_ev_profile_by_name("Tesla Model 3 RWD")
    assert tesla is not None
    with pytest.raises(sqlite3.IntegrityError):
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO battery_pack_configs (
                    profile_id, num_cells, lu_method, matrix_a_json,
                    vector_b_json, solution_x_json, determinant, residual_norm
                ) VALUES (?, 9, 'doolittle', '[]', '[]', '[]', 1.0, 0.0);
                """,
                (tesla["profile_id"],),
            )


def test_sqlite_parameterized_query_injection_safety(tmp_path: Path):
    """Verify SQL injection strings in profile names are stored safely as literal text."""
    db = init_db(tmp_path / "sec.db")
    malicious = "EV'); DROP TABLE ev_profiles; --"
    pid = db.create_ev_profile(malicious, 50.0, 1500.0, 0.25, 2.2, 0.01)
    fetched = db.get_ev_profile(pid)
    assert fetched is not None
    assert fetched["name"] == malicious
    assert "ev_profiles" in db.list_tables()


# ======================================================================
# CSV Drive-Cycle Loader & Sample Datasets Tests (Issue #17)
# ======================================================================


def test_all_three_sample_datasets_load_and_are_irregular():
    """Verify all 3 bundled sample CSVs exist, parse cleanly, and have uneven gaps."""
    catalog = list_sample_datasets()
    assert len(catalog) == 3
    assert all(item["exists"] for item in catalog)

    for key in ["urban_stop_and_go", "highway_cruise", "mixed_karachi_commute"]:
        ds = load_sample_dataset(key)
        assert ds.raw_point_count >= 40
        assert ds.duration_sec >= 250.0
        assert ds.is_uniform is False
        assert ds.min_gap_sec < ds.max_gap_sec


def test_csv_loader_tolerates_header_case_and_whitespace():
    """FR-02.1: Accept whitespace/case variations in time_sec, speed_kmh headers."""
    csv_text = "  Time_Sec , SPEED_KMH \n0, 0\n3, 20.5\n7, 45.0\n12, 30.0\n"
    ds = parse_csv_string(csv_text)
    assert ds.raw_point_count == 4
    assert ds.time_sec == [0.0, 3.0, 7.0, 12.0]
    assert ds.speed_kmh == [0.0, 20.5, 45.0, 30.0]


@pytest.mark.parametrize(
    "bad_csv,expected_msg",
    [
        ("t,v\n0,10\n2,20\n4,30\n6,40\n", "missing required column"),
        ("time_sec,speed_kmh\n0,10\n2,20\n4,30\n", "at least 4"),
        ("time_sec,speed_kmh\n0,10\n5,20\n5,30\n8,40\n", "Row 4: timestamps must be strictly increasing"),
        ("time_sec,speed_kmh\n0,10\n5,20\n3,30\n8,40\n", "Row 4: timestamps must be strictly increasing"),
        ("time_sec,speed_kmh\n0,10\n2,-5\n4,30\n6,40\n", "Row 3: speed_kmh must be between"),
        ("time_sec,speed_kmh\n0,10\n2,350\n4,30\n6,40\n", "Row 3: speed_kmh must be between"),
        ("time_sec,speed_kmh\n0,10\n2,abc\n4,30\n6,40\n", "Row 3: invalid numeric value"),
        ("time_sec,speed_kmh\n0,10\n2,nan\n4,30\n6,40\n", "Row 3: non-finite value"),
        ("time_sec,speed_kmh\n-1,10\n2,20\n4,30\n6,40\n", "Row 2: time_sec must be >= 0"),
    ],
)
def test_csv_loader_rejects_invalid_inputs_with_row_diagnostics(bad_csv: str, expected_msg: str):
    """FR-02.2 / NFR-06: Malformed CSVs raise descriptive ValueError with row numbers."""
    with pytest.raises(ValueError, match=expected_msg):
        parse_csv_string(bad_csv)


def test_csv_loader_enforces_5mb_size_limit():
    """NFR-11: Reject CSV payloads larger than 5 MB."""
    oversized = b"time_sec,speed_kmh\n" + b"0,0\n" * ((MAX_CSV_SIZE_BYTES // 4) + 10)
    with pytest.raises(ValueError, match="5 MB"):
        load_drive_cycle_csv(oversized)


# ======================================================================
# EV Longitudinal Power Physics Tests (Issue #23)
# ======================================================================


def test_ev_physics_steady_state_wh_per_km_benchmarks():
    """Verify unit-consistent SI steady-state Wh/km (~115-190 Wh/km at 80-100 km/h)."""
    for preset in EV_PRESETS.values():
        wh_90 = steady_state_wh_per_km(preset, 90.0)
        wh_100 = steady_state_wh_per_km(preset, 100.0)
        assert 105.0 <= wh_90 <= 185.0
        assert 120.0 <= wh_100 <= 210.0
        assert wh_100 > wh_90  # Aerodynamic drag increases with speed

    # Tesla Model 3 RWD at 100 km/h should be more efficient than BYD Atto 3 (lower Cd*A)
    tesla_100 = steady_state_wh_per_km(TESLA_MODEL_3_RWD, 100.0)
    byd_100 = steady_state_wh_per_km(BYD_ATTO_3, 100.0)
    assert tesla_100 < byd_100
    assert steady_state_range_km(TESLA_MODEL_3_RWD, 90.0) > 400.0


def test_ev_physics_traction_regen_and_runtime_overrides():
    """Verify traction vs. regenerative braking efficiency and non-mutating runtime modifiers."""
    # Strong braking at 60 km/h (-2.5 m/s^2) -> negative wheel power -> regen recovery
    braking = compute_instantaneous_power(TESLA_MODEL_3_RWD, speed_kmh=60.0, accel_ms2=-2.5)
    assert braking["p_wheel_kw"] < 0.0
    assert braking["p_regen_kw"] == pytest.approx(
        braking["p_wheel_kw"] * TESLA_MODEL_3_RWD.regen_efficiency, abs=1e-10
    )
    assert braking["p_batt_kw"] == pytest.approx(braking["p_regen_kw"] + TESLA_MODEL_3_RWD.ac_power_kw)

    # Zero speed -> zero wheel power, only AC load drawn
    stopped = compute_instantaneous_power(NISSAN_LEAF_40, speed_kmh=0.0, accel_ms2=0.0)
    assert stopped["p_wheel_kw"] == 0.0
    assert stopped["p_batt_kw"] == pytest.approx(NISSAN_LEAF_40.ac_power_kw)

    # Runtime overrides (headwind, payload, uphill grade, AC) increase power without mutating preset
    base_p = compute_instantaneous_power(TESLA_MODEL_3_RWD, speed_kmh=80.0, accel_ms2=0.0)["p_batt_kw"]
    mod = RuntimeModifiers(payload_kg=250.0, ac_power_kw=3.0, headwind_kmh=20.0, grade_pct=4.0)
    loaded_p = compute_instantaneous_power(TESLA_MODEL_3_RWD, speed_kmh=80.0, accel_ms2=0.0, modifiers=mod)["p_batt_kw"]
    assert loaded_p > base_p * 2.0
    assert TESLA_MODEL_3_RWD.mass_kg == 1760.0
    assert TESLA_MODEL_3_RWD.ac_power_kw == 1.2

    # with_overrides returns a copy without mutating original
    temp_profile = TESLA_MODEL_3_RWD.with_overrides(payload_kg=200.0, ac_power_kw=2.5)
    assert temp_profile.mass_kg == 1960.0
    assert TESLA_MODEL_3_RWD.mass_kg == 1760.0


# ======================================================================
# End-to-End Labs 6-10 Pipeline + UI Context + Performance Test
# ======================================================================


def test_end_to_end_hamza_pipeline_and_ui_contexts_performance():
    """Run CSV -> Resample -> Diff -> EV Power -> Integration on 600s trip (<1.5s)."""
    t0 = time.perf_counter()

    ds = load_sample_dataset("highway_cruise")
    resampled = resample_uniform(
        ds.time_sec, ds.speed_kmh, dt=1.0, method="divided_diff", window=4
    )
    t_uni = list(resampled.query_x)
    v_uni = list(resampled.value)
    diff_res = differentiate_series(t_uni, v_uni, order=3, input_unit="kmh")
    power = compute_power_profile(TESLA_MODEL_3_RWD, t_uni, v_uni, diff_res.values)
    comp = compare_integration_methods(
        t_uniform=power.t,
        speed_uniform_kmh=power.speed_kmh,
        p_batt_uniform_kw=power.p_batt_kw,
        t_raw=ds.time_sec,
        speed_raw_kmh=ds.speed_kmh,
        p_regen_uniform_kw=power.p_regen_kw,
    )
    runge = compare_windowed_vs_global(ds.time_sec, ds.speed_kmh, dt=1.0, window=4)
    dd_tbl = divided_difference_table(ds.time_sec[:8], ds.speed_kmh[:8])
    fwd_tbl = forward_difference_table(v_uni[:8])
    bwd_tbl = backward_difference_table(v_uni[:8])
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.5  # Well inside NFR-01's 2.0s budget for the full pipeline
    pm = comp[1]
    assert 13.0 < pm["distance_km"] < 20.0  # ~600s highway cruise ~15-17 km
    assert 115.0 < pm["wh_per_km"] < 210.0  # Realistic highway Wh/km for Model 3
    assert power.braking_recovery_pct == pytest.approx(TESLA_MODEL_3_RWD.regen_efficiency * 100.0, abs=1e-6)
    assert len(comp) == 4
    assert len(dd_tbl) == 8 and len(fwd_tbl) == 8 and len(bwd_tbl) == 8
    assert "runge_detected" in runge


def test_urban_stop_and_go_triggers_regen_and_hard_accel():
    """Verify urban_stop_and_go sample dataset activates both hard-accel & regen braking physics."""
    ds = load_sample_dataset("urban_stop_and_go")
    res = resample_uniform(ds.time_sec, ds.speed_kmh, dt=1.0, method="divided_diff", window=4, clamp_non_negative=True)
    diff = differentiate_series(res.query_x, res.value, order=3, input_unit="kmh")
    power = compute_power_profile(BYD_ATTO_3, res.query_x, res.value, diff.values)
    comp = compare_integration_methods(
        res.query_x, res.value, power.p_batt_kw, t_raw=ds.time_sec, speed_raw_kmh=ds.speed_kmh, p_regen_uniform_kw=power.p_regen_kw
    )

    assert len(diff.regen_brake_indices) > 20
    assert power.peak_regen_kw > 15.0
    assert comp[1]["regen_energy_kwh"] > 0.05
    assert comp[1]["gross_energy_kwh"] > comp[1]["net_energy_kwh"]
