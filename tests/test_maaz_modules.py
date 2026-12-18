"""Verification tests for Maaz Ahmed's EcoRoute modules (Labs 11-13, Pipeline, Export & NFR-01).

Covers Tickets #13, #26-#29, #33-#34, #40, #42, #44, #48:
- Lab 11: Euler & Improved Euler (Heun) vs exact analytical ODE solutions & step-count guard.
- Lab 12: RK2, RK3, RK4 convergence orders (O(h) -> O(h^4)) & Battery SoC conservation.
- Lab 13: Golden Section Search (min/max), SymPy EVT cross-check, AC/headwind/payload sweeps.
- Integration: Full 600-second pipeline performance (< 2.0s NFR-01), SQLite save & CSV/MD export.
"""

from __future__ import annotations

import csv
import io
import math
from pathlib import Path

import pytest

from database.db import EcoRouteDB
from ecoroute_core.ode import (
    benchmark_ode_solvers,
    euler,
    improved_euler,
    rk2,
    rk3,
    rk4,
    simulate_battery_soc,
    step_size_truncation_study,
)
from ecoroute_core.optimization import (
    build_speed_efficiency_curve,
    find_optimal_cruising_speed,
    golden_section_max,
    golden_section_min,
    sweep_ac_sensitivity,
    sweep_headwind_sensitivity,
    sweep_payload_sensitivity,
)
from physics.ev_model import BYD_ATTO_3, NISSAN_LEAF_40, TESLA_MODEL_3_RWD, RuntimeModifiers
from services.csv_loader import TripDataset, load_sample_dataset
from services.pipeline import (
    SimulationConfig,
    export_markdown_report,
    export_telemetry_csv,
    run_full_simulation,
    save_simulation_to_db,
)


# ---------------------------------------------------------------------------
# Labs 11-12: ODE Solvers (Euler, Improved Euler, RK2, RK3, RK4)
# ---------------------------------------------------------------------------


def test_ode_step_count_avoids_float_overshoot() -> None:
    """0.1 + 0.1 + 0.1 == 0.30000000000000004 must NOT produce 4 steps on [0, 0.3]."""
    res = euler(lambda t, y: 1.0, t0=0.0, y0=0.0, t_end=0.3, h=0.1)
    assert res.num_steps == 3
    assert len(res.t) == 4
    assert res.t[-1] == pytest.approx(0.3, abs=1e-12)
    assert res.y[-1] == pytest.approx(0.3, abs=1e-12)


def test_lab11_euler_and_improved_euler_analytical_accuracy() -> None:
    """Verify Lab 11 Task 1 IVP: y' = 2 - e^(-4t) - 2y, y(0) = 1.

    Exact analytical solution: y(t) = 1 + 0.5*e^(-4t) - 0.5*e^(-2t).
    """
    f = lambda t, y: 2.0 - math.exp(-4.0 * t) - 2.0 * y
    exact = lambda t: 1.0 + 0.5 * math.exp(-4.0 * t) - 0.5 * math.exp(-2.0 * t)

    res_e_coarse = euler(f, 0.0, 1.0, 0.5, 0.1)
    res_e_fine = euler(f, 0.0, 1.0, 0.5, 0.05)
    err_e_coarse = abs(res_e_coarse.y[-1] - exact(0.5))
    err_e_fine = abs(res_e_fine.y[-1] - exact(0.5))
    # O(h) halving ratio ~= 2
    assert err_e_coarse / err_e_fine > 1.7

    res_heun_coarse = improved_euler(f, 0.0, 1.0, 0.5, 0.1)
    res_heun_fine = improved_euler(f, 0.0, 1.0, 0.5, 0.05)
    err_h_coarse = abs(res_heun_coarse.y[-1] - exact(0.5))
    err_h_fine = abs(res_heun_fine.y[-1] - exact(0.5))
    # O(h^2) halving ratio ~= 4 and significantly more accurate than Euler
    assert err_h_coarse < err_e_coarse
    assert err_h_coarse / err_h_fine > 3.5


def test_lab12_rk2_rk3_rk4_order_of_accuracy() -> None:
    """Verify Lab 12 Task 1c IVP: y' = -2y + x^3*e^(-2x), y(0) = 1.

    Exact analytical solution: y(x) = (1 + x^4 / 4) * e^(-2x).
    """
    f = lambda x, y: -2.0 * y + (x**3) * math.exp(-2.0 * x)
    exact_1 = (1.0 + 0.25) * math.exp(-2.0)

    e_err = abs(euler(f, 0.0, 1.0, 1.0, 0.1).y[-1] - exact_1)
    rk2_err = abs(rk2(f, 0.0, 1.0, 1.0, 0.1).y[-1] - exact_1)
    rk3_err = abs(rk3(f, 0.0, 1.0, 1.0, 0.1).y[-1] - exact_1)
    rk4_err = abs(rk4(f, 0.0, 1.0, 1.0, 0.1).y[-1] - exact_1)

    assert rk4_err < rk3_err < rk2_err < e_err
    assert rk4_err < 1e-5

    # Verify O(h^4) convergence for RK4 (error ratio ~= 16 when halving h)
    rk4_err_coarse = abs(rk4(f, 0.0, 1.0, 1.0, 0.2).y[-1] - exact_1)
    assert rk4_err_coarse / rk4_err > 12.0


def test_battery_soc_conservation_constant_power() -> None:
    """Constant 12 kW draw for 300s (1 kWh) on a 60 kWh battery must drop SoC by 1/60 * 100%."""
    t_grid = [float(i) for i in range(0, 301, 10)]
    p_kw = [12.0] * len(t_grid)
    res = simulate_battery_soc(
        t_grid=t_grid,
        p_batt_kw=p_kw,
        battery_capacity_kwh=60.0,
        initial_soc_pct=80.0,
        method="rk4",
        step_h=5.0,
        soc_voltage_sag_coeff=0.0,
    )
    expected_drop = (12.0 * 300.0 / 3600.0) / 60.0 * 100.0  # 1.666667%
    assert res.y[-1] == pytest.approx(80.0 - expected_drop, abs=1e-9)


def test_ode_benchmarker_and_truncation_study() -> None:
    t_grid = [float(i) for i in range(0, 121)]
    p_kw = [15.0 + 10.0 * math.sin(0.1 * t) for t in t_grid]
    bench = benchmark_ode_solvers(t_grid, p_kw, battery_capacity_kwh=60.0, initial_soc_pct=85.0, step_h=5.0)
    assert len(bench["summary_rows"]) == 5
    assert set(bench["results"].keys()) == {"euler", "improved_euler", "rk2", "rk3", "rk4"}

    study = step_size_truncation_study(t_grid, p_kw, battery_capacity_kwh=60.0, step_sizes=(1.0, 5.0, 10.0))
    assert len(study) == 3
    assert study[-1]["euler_abs_error"] >= study[0]["euler_abs_error"]


# ---------------------------------------------------------------------------
# Lab 13: Golden Section Search & EV Eco-Cruising Speed Optimization
# ---------------------------------------------------------------------------


def test_lab13_golden_section_min_and_max() -> None:
    """Verify Lab 13 manual Task 4a: f(x) = x^2 + 2x on [-3, 5] -> min at x = -1."""
    res_min = golden_section_min(lambda x: x**2 + 2.0 * x, a=-3.0, b=5.0, tol=1e-6)
    assert res_min.converged
    assert res_min.x_opt == pytest.approx(-1.0, abs=1e-5)
    assert res_min.f_opt == pytest.approx(-1.0, abs=1e-5)
    assert len(res_min.history) > 10

    res_max = golden_section_max(lambda x: -(x - 3.5) ** 2 + 10.0, a=0.0, b=7.0, tol=1e-6)
    assert res_max.converged
    assert res_max.x_opt == pytest.approx(3.5, abs=1e-5)
    assert res_max.f_opt == pytest.approx(10.0, abs=1e-5)


@pytest.mark.parametrize("profile", [TESLA_MODEL_3_RWD, BYD_ATTO_3, NISSAN_LEAF_40])
def test_optimal_cruising_speed_matches_sympy_evt(profile) -> None:
    """Golden Section optimal speed v* must agree with SymPy EVT analytical root within 1e-4 km/h."""
    opt = find_optimal_cruising_speed(profile, v_min_kmh=15.0, v_max_kmh=160.0, tol=1e-5, verify_with_evt=True)
    assert 20.0 <= opt["optimal_speed_kmh"] <= 90.0
    assert opt["max_range_km"] > 200.0
    assert opt["abs_diff_vs_evt_kmh"] is not None
    assert opt["abs_diff_vs_evt_kmh"] < 1e-4


def test_eco_speed_sensitivity_physical_monotonicity() -> None:
    """Higher AC load must shift optimal speed upward & lower max range; headwind/payload lower range."""
    ac_rows = sweep_ac_sensitivity(TESLA_MODEL_3_RWD, ac_values_kw=(0.0, 1.5, 3.5))
    assert ac_rows[2]["optimal_speed_kmh"] > ac_rows[1]["optimal_speed_kmh"] > ac_rows[0]["optimal_speed_kmh"]
    assert ac_rows[2]["max_range_km"] < ac_rows[1]["max_range_km"] < ac_rows[0]["max_range_km"]

    wind_rows = sweep_headwind_sensitivity(TESLA_MODEL_3_RWD, headwind_values_kmh=(0.0, 15.0, 35.0))
    assert wind_rows[2]["max_range_km"] < wind_rows[1]["max_range_km"] < wind_rows[0]["max_range_km"]

    mass_rows = sweep_payload_sensitivity(TESLA_MODEL_3_RWD, payload_values_kg=(0.0, 150.0, 350.0))
    assert mass_rows[2]["max_range_km"] < mass_rows[1]["max_range_km"] < mass_rows[0]["max_range_km"]

    curve = build_speed_efficiency_curve(TESLA_MODEL_3_RWD, num_points=25)
    assert len(curve) == 25


# ---------------------------------------------------------------------------
# End-to-End Pipeline, Persistence, Report Export & NFR-01 (< 2.0s for 600s)
# ---------------------------------------------------------------------------


def test_end_to_end_pipeline_db_and_exports(tmp_path: Path) -> None:
    db = EcoRouteDB(db_path=tmp_path / "test_ecoroute.db", auto_init=True)
    dataset = load_sample_dataset("mixed_karachi_commute")
    report = run_full_simulation(
        profile=TESLA_MODEL_3_RWD,
        dataset=dataset,
        modifiers=RuntimeModifiers(payload_kg=75.0, ac_power_kw=1.5),
        config=SimulationConfig(initial_soc_pct=85.0, ode_step_h=5.0),
    )

    assert report.primary_integration["distance_km"] > 0.0
    assert report.primary_integration["net_energy_kwh"] > 0.0
    assert report.primary_ode.y[-1] < 85.0
    assert report.optimization["optimal_speed_kmh"] > 20.0

    # Persistence round-trip
    trip_id, run_id = save_simulation_to_db(db, report)
    assert trip_id > 0 and run_id > 0
    runs = db.list_simulation_runs()
    assert len(runs) == 1
    assert runs[0]["profile_name"] == TESLA_MODEL_3_RWD.name
    assert len(db.get_telemetry_points(trip_id, is_interpolated=1)) == len(report.t_uniform)

    # CSV & Markdown exports
    csv_text = export_telemetry_csv(report)
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0][0] == "time_sec"
    assert len(rows) == len(report.t_uniform) + 1

    md_text = export_markdown_report(report)
    assert "EcoRoute" in md_text
    assert "Golden Section" in md_text
    assert "Battery SoC ODE Solver Benchmark" in md_text


def test_nfr01_600_second_drive_cycle_under_2_seconds() -> None:
    """NFR-01: Full end-to-end pipeline on a 600-second irregular drive cycle must finish in < 2.0s."""
    times: list[float] = []
    speeds: list[float] = []
    t = 0.0
    step_pattern = [3.0, 5.0, 2.5, 6.5, 4.0]
    idx = 0
    while t < 600.0:
        times.append(t)
        v = 55.0 + 30.0 * math.sin(t / 45.0) + 10.0 * math.sin(t / 13.0)
        speeds.append(max(0.0, v))
        t += step_pattern[idx % len(step_pattern)]
        idx += 1
    times.append(600.0)
    speeds.append(0.0)

    gaps = [times[i + 1] - times[i] for i in range(len(times) - 1)]
    ds = TripDataset(
        trip_name="Synthetic 600s Benchmark",
        source_filename="bench_600s.csv",
        time_sec=times,
        speed_kmh=speeds,
        raw_point_count=len(times),
        duration_sec=600.0,
        min_gap_sec=min(gaps),
        max_gap_sec=max(gaps),
        mean_gap_sec=sum(gaps) / len(gaps),
        is_uniform=False,
    )

    report = run_full_simulation(
        profile=TESLA_MODEL_3_RWD,
        dataset=ds,
        config=SimulationConfig(initial_soc_pct=85.0, dt_resample=1.0, ode_step_h=5.0),
    )
    assert len(report.t_uniform) == 601
    assert report.elapsed_total_sec < 2.0, f"NFR-01 violated: took {report.elapsed_total_sec:.3f}s"
