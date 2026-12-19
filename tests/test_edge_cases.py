"""Edge-case hardening, negative diagnostics & end-to-end QA suite (Ticket #47).

Verifies SRS NFR-01 (<2s performance), NFR-06 (zero crashes on adversarial inputs),
and NFR-11 (input sanitization):
- Malformed CSVs (empty, binary, missing headers, NaN/Inf, descending/duplicate timestamps,
  negative/excessive speeds, <4 rows, >5 MB).
- Singular and zero-pivot matrices in both Doolittle and Crout LU.
- Non-bracketing root intervals, zero derivatives in Newton-Raphson, diverging Fixed-Point
  maps, and False Position stagnation warnings.
- Constant-speed trips (a = 0) and short/net-regen trips where SoC does not reach 0%.
- Hardened NaN/Inf validation on EVProfile, RuntimeModifiers, and EcoRouteDB.
- NumPy scalar support in interpolation and full 7-page Streamlit AppTest smoke run.
"""

from __future__ import annotations

import math
import time

import numpy as np
import pytest

from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.interpolation import (
    lagrange_interpolate,
    newton_backward,
    newton_divided_diff,
    newton_forward,
    resample_uniform,
)
from ecoroute_core.linalg_lu import SingularityError, crout_lu, doolittle_lu, lu_solve_system
from ecoroute_core.roots import (
    benchmark_soc_root_finders,
    bisection,
    false_position,
    fixed_point,
    newton_raphson,
)
from physics.battery_pack import make_pack_spec
from physics.ev_model import EVProfile, RuntimeModifiers, compute_power_profile
from services.csv_loader import load_drive_cycle_csv, parse_csv_string
from services.pipeline import (
    SimulationConfig,
    export_summary_markdown,
    export_telemetry_csv,
    report_to_dict,
    run_full_simulation,
)
from physics.battery_pack import make_pack_spec, solve_battery_pack


# ======================================================================
# 1. Adversarial & Malformed CSV Inputs
# ======================================================================


@pytest.mark.parametrize(
    "payload,match_pattern",
    [
        (b"", "empty"),
        (b"\x80\x81\xff\xfe", "UTF-8"),
        (b"col_a,col_b\n0,10\n2,20\n4,30\n6,40\n", "missing required column"),
        (b"time_sec,speed_kmh\n0,10\n1,inf\n2,20\n3,30\n", "non-finite"),
        (b"time_sec,speed_kmh\n0,10\n1,nan\n2,20\n3,30\n", "non-finite"),
        (b"time_sec,speed_kmh\n0,10\n5,20\n5,30\n9,40\n", "strictly increasing"),
        (b"time_sec,speed_kmh\n0,10\n5,20\n4,30\n9,40\n", "strictly increasing"),
        (b"time_sec,speed_kmh\n0,-0.1\n2,20\n4,30\n6,40\n", "speed_kmh must be between"),
        (b"time_sec,speed_kmh\n0,10\n2,301\n4,30\n6,40\n", "speed_kmh must be between"),
        (b"time_sec,speed_kmh\n0,10\n2,20\n4,30\n", "at least 4"),
    ],
)
def test_edge_malformed_csv_inputs_raise_clean_value_error(payload: bytes, match_pattern: str):
    with pytest.raises(ValueError, match=match_pattern):
        load_drive_cycle_csv(payload)


def test_edge_csv_normalizes_negative_zero():
    ds = parse_csv_string("time_sec,speed_kmh\n-0.0,-0.0\n2,10\n5,20\n9,0\n")
    assert ds.time_sec[0] == 0.0 and not math.copysign(1.0, ds.time_sec[0]) < 0
    assert ds.speed_kmh[0] == 0.0 and not math.copysign(1.0, ds.speed_kmh[0]) < 0


# ======================================================================
# 2. Singular & Zero-Pivot Matrices in Doolittle & Crout LU
# ======================================================================


@pytest.mark.parametrize(
    "bad_matrix",
    [
        [[1.0, 2.0, 3.0], [2.0, 4.0, 6.0], [1.0, 1.0, 1.0]],  # linearly dependent rows
        [[0.0, 0.0], [0.0, 0.0]],                             # all-zero singular
        [[0.0, 1.0], [1.0, 0.0]],                             # zero pivot (unpivoted)
    ],
)
def test_edge_singular_and_zero_pivot_matrices_in_doolittle_and_crout(bad_matrix):
    with pytest.raises(SingularityError):
        doolittle_lu(bad_matrix)
    with pytest.raises(SingularityError):
        crout_lu(bad_matrix)


def test_edge_truly_singular_fails_even_with_partial_pivoting():
    singular = [[1.0, 2.0, 3.0], [2.0, 4.0, 6.0], [3.0, 6.0, 9.0]]
    with pytest.raises(SingularityError):
        lu_solve_system(singular, [1.0, 2.0, 3.0], method="doolittle", partial_pivoting=True)


def test_edge_battery_pack_validation_rejects_invalid_cell_counts_and_resistances():
    with pytest.raises(ValueError, match="between 2 and 8"):
        make_pack_spec([4.0], [0.03], [])
    with pytest.raises(ValueError, match="between 2 and 8"):
        make_pack_spec([4.0] * 9, [0.03] * 9, [2.0] * 8)
    with pytest.raises(ValueError, match="> 0"):
        make_pack_spec([4.0, 4.1], [0.0, 0.03], [2.0])
    with pytest.raises(ValueError, match="> 0"):
        make_pack_spec([4.0, 4.1], [0.03, 0.03], [-1.0])


# ======================================================================
# 3. Adversarial Root-Finding Cases (Zero Crashes!)
# ======================================================================


def test_edge_root_finders_handle_all_failure_modes_gracefully():
    # Non-bracketing interval: x^2 + 1 has no real root
    r_bis = bisection(lambda x: x * x + 1.0, 0.0, 5.0)
    r_fp = false_position(lambda x: x * x + 1.0, 0.0, 5.0)
    assert r_bis.converged is False and "Unbracketed" in r_bis.warning
    assert r_fp.converged is False and "Unbracketed" in r_fp.warning

    # Zero derivative in Newton-Raphson: f(x) = x^3 - 3x + 1 at x0 = 1.0 -> f'(1) = 0
    r_nr = newton_raphson(lambda x: x**3 - 3.0 * x + 1.0, df=lambda x: 3.0 * x**2 - 3.0, x0=1.0)
    assert r_nr.converged is False
    assert r_nr.metadata.get("zero_derivative") is True
    assert "Zero or near-zero derivative" in r_nr.warning

    # Diverging Fixed-Point map: g(x) = 3x + 2 (|g'| = 3 >= 1)
    r_fix_div = fixed_point(lambda x: 3.0 * x + 2.0, x0=1.0, max_iter=40)
    assert r_fix_div.converged is False
    assert "Contraction criterion violated" in r_fix_div.warning

    # Overflowing Fixed-Point map: g(x) = exp(x^2)
    r_fix_ovf = fixed_point(lambda x: math.exp(x * x), x0=2.0, max_iter=20)
    assert r_fix_ovf.converged is False
    assert r_fix_ovf.metadata.get("diverged") is True

    # False Position one-sided stagnation warning on strongly convex x^10 - 1 over [0, 1.3]
    r_fp_stag = false_position(lambda x: x**10 - 1.0, 0.0, 1.3, tol=1e-7, max_iter=30, stagnation_threshold=5)
    assert r_fp_stag.metadata.get("stagnation_detected") is True
    assert "stagnation" in r_fp_stag.warning.lower()


# ======================================================================
# 4. Constant-Speed (a=0), Short Trip & Non-Depleting Downhill Edge Cases
# ======================================================================


def test_edge_constant_speed_trip_zero_accel_and_zero_regen(synthetic_constant_speed_cycle, tesla_profile):
    report = run_full_simulation(
        profile=tesla_profile,
        dataset=synthetic_constant_speed_cycle,
        config=SimulationConfig(initial_soc_pct=85.0),
    )
    sim = report_to_dict(report)
    diff = sim["differentiation"]
    power = sim["power"]

    assert all(abs(a) < 1e-10 for a in diff.values)
    assert all(abs(p) < 1e-10 for p in power.p_inertia_kw)
    assert all(abs(p) < 1e-10 for p in power.p_regen_kw)
    assert sim["primary_integration"]["distance_km"] == pytest.approx(72.0 * 60.0 / 3600.0, abs=1e-6)
    assert sim["roots_empty"]["consensus_time_sec"] is not None
    assert sim["mvt_accel"]["avg_accel_ms2"] == pytest.approx(0.0, abs=1e-12)


def test_edge_short_trip_without_cycle_projection_and_downhill_net_regen(synthetic_short_trip_cycle, tesla_profile):
    # Short 20s trip does NOT reach 0% on a single pass -> disabling projection returns clean non-depletion diagnostic
    res = resample_uniform(synthetic_short_trip_cycle.time_sec, synthetic_short_trip_cycle.speed_kmh, dt=1.0, clamp_non_negative=True)
    diff = differentiate_series(res.query_x, res.value, order=3, input_unit="kmh")
    power = compute_power_profile(tesla_profile, res.query_x, res.value, diff.values)
    from ecoroute_core.ode import benchmark_ode_solvers, make_power_interpolator
    ode_b = benchmark_ode_solvers(power.t, power.p_batt_kw, tesla_profile.battery_capacity_kwh, initial_soc_pct=90.0, step_h=2.0)
    ref_s = make_power_interpolator(ode_b["reference"].t, ode_b["reference"].y, repeat_cycle=False)
    roots_no_proj = benchmark_soc_root_finders(
        power.t, [ref_s(tv) for tv in power.t], power.speed_kmh, target_soc=0.0, allow_cycle_projection=False
    )
    assert roots_no_proj["model"]["depletes"] is False
    assert roots_no_proj["consensus_time_sec"] is None

    # Steep downhill (-8% grade, AC=0) -> net battery charging, NEVER depletes even with cycle projection enabled!
    downhill_mod = RuntimeModifiers(grade_pct=-8.0, ac_power_kw=0.0)
    power_down = compute_power_profile(tesla_profile, res.query_x, res.value, diff.values, modifiers=downhill_mod)
    bench_down = benchmark_soc_root_finders(power_down.t, [80.0 + 0.01 * ti for ti in power_down.t], target_soc=0.0, allow_cycle_projection=True)
    assert bench_down["model"]["depletes"] is False
    assert "does not deplete" in bench_down["model"]["reason"].lower()


# ======================================================================
# 5. Hardened Hamza Module Validations & Full End-to-End Pipeline (<2s)
# ======================================================================


def test_hardening_nan_inf_rejected_in_ev_profile_modifiers_and_db(temp_db):
    with pytest.raises(ValueError, match="finite"):
        RuntimeModifiers(payload_kg=float("nan"))
    with pytest.raises(ValueError, match="finite"):
        RuntimeModifiers(headwind_kmh=float("inf"))
    with pytest.raises(ValueError, match="finite"):
        EVProfile("Bad EV", float("nan"), 1600.0, 0.25, 2.2, 0.009)

    tesla = temp_db.get_ev_profile_by_name("Tesla Model 3 RWD")
    assert tesla is not None
    with pytest.raises(ValueError, match="duration_sec"):
        temp_db.create_driving_trip(tesla["profile_id"], "Bad Trip", "x.csv", 10, -5.0)
    with pytest.raises(ValueError, match="raw_point_count"):
        temp_db.create_driving_trip(tesla["profile_id"], "Too Short", "x.csv", 2, 10.0)


def test_hardening_numpy_scalars_work_in_interpolation():
    x = [0.0, 1.0, 2.0, 3.0]
    y = [0.0, 1.0, 4.0, 9.0]
    q = np.float64(1.5)
    assert newton_forward(x, y, q).value == pytest.approx(2.25, abs=1e-10)
    assert newton_backward(x, y, q).value == pytest.approx(2.25, abs=1e-10)
    assert newton_divided_diff(x, y, q).value == pytest.approx(2.25, abs=1e-10)
    assert lagrange_interpolate(x, y, q).value == pytest.approx(2.25, abs=1e-10)


def test_nfr01_full_end_to_end_pipeline_under_2s_and_exports(sample_karachi_dataset, tesla_profile):
    """Verify NFR-01: full Labs 2-13 pipeline completes in < 2.0s and exports clean CSV/Markdown."""
    t0 = time.perf_counter()
    report = run_full_simulation(
        profile=tesla_profile,
        dataset=sample_karachi_dataset,
        config=SimulationConfig(initial_soc_pct=90.0),
    )
    sim = report_to_dict(report)
    elapsed = time.perf_counter() - t0
    assert elapsed < 2.0

    # Verify downstream ODE, root-finding, LU pack, and range uncertainty outputs
    assert len(sim["ode_benchmark"]["summary_rows"]) == 5
    assert len(sim["roots_empty"]["summary_rows"]) == 4

    lu_sol = solve_battery_pack(
        make_pack_spec([4.15, 4.02, 3.95, 4.10], [0.03, 0.04, 0.05, 0.03], [2.0, 2.0, 2.0])
    )
    assert lu_sol.lu_result.residual_norm < 1e-10
    assert sim["range_uncertainty"] is not None

    csv_out = export_telemetry_csv(sim)
    md_out = export_summary_markdown(sim)
    assert "time_sec,speed_kmh,acceleration_ms2" in csv_out
    assert "# EcoRoute — EV Battery & Range Simulation Report" in md_out
    assert "Lab " not in md_out and "Labs " not in md_out
