"""End-to-end EcoRoute simulation pipeline orchestrator, DB persister, and report exporter.

Implements SRS Section 2.1, FR-14, NFR-01 (< 2.0s for 600s trip), NFR-12, and Tickets #44 & #48:
- Connects CSV -> Labs 6-7 Interpolation -> Lab 8 Differentiation -> EV Power Physics
  -> Labs 9-10 Integration -> Labs 11-12 Battery SoC ODEs -> Lab 13 Golden Section Optimizer
  -> optional plug-in hooks for Omer's Labs 2-5 (Errors, Calculus, Root-Finding).
- Persists trips, telemetry points, and simulation runs cleanly into SQLite (EcoRouteDB).
- Exports processed 1-second telemetry CSV and formatted Markdown benchmark reports.
"""

from __future__ import annotations

import csv
import importlib
import io
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from database.db import EcoRouteDB
from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.integration import compare_integration_methods
from ecoroute_core.interpolation import resample_uniform
from ecoroute_core.ode import (
    benchmark_ode_solvers,
    estimate_depletion_horizon_sec,
    make_power_interpolator,
    simulate_battery_soc,
)
from ecoroute_core.optimization import find_optimal_cruising_speed
from ecoroute_core.types import DifferentiationResult, InterpolationResult, ODEResult
from physics.ev_model import EVProfile, PowerBreakdown, RuntimeModifiers, compute_power_profile
from services.csv_loader import TripDataset


@dataclass
class SimulationConfig:
    """User-configurable numerical pipeline settings for a full EcoRoute run."""

    initial_soc_pct: float = 85.0
    dt_resample: float = 1.0
    interp_method: str = "divided_diff"
    interp_window: Optional[int] = 4
    diff_order: int = 3
    integration_method: str = "simpson_1_3"
    ode_method: str = "rk4"
    ode_step_h: float = 5.0
    soc_voltage_sag_coeff: float = 0.05
    root_method: str = "newton_raphson"
    root_tol: float = 1e-6
    opt_v_min_kmh: float = 15.0
    opt_v_max_kmh: float = 160.0
    opt_tol: float = 1e-5
    verify_opt_with_evt: bool = True


@dataclass
class SimulationReport:
    """Complete typed output bundle from an end-to-end EcoRoute pipeline run."""

    profile: EVProfile
    modifiers: RuntimeModifiers
    dataset: TripDataset
    config: SimulationConfig
    resampled: InterpolationResult
    t_uniform: List[float]
    v_uniform_kmh: List[float]
    differentiation: DifferentiationResult
    power: PowerBreakdown
    integration_comparison: List[Dict[str, Any]]
    primary_integration: Dict[str, Any]
    ode_benchmark: Dict[str, Any]
    primary_ode: ODEResult
    soc_on_uniform_grid: List[float]
    optimization: Dict[str, Any]
    projected_depletion_sec: Optional[float]
    projected_remaining_range_km: Optional[float]
    propagated_error_pct: float
    elapsed_total_sec: float
    optional_roots: Optional[Dict[str, Any]] = None
    optional_errors: Optional[Dict[str, Any]] = None
    stage_timings_ms: Dict[str, float] = field(default_factory=dict)


def _try_optional_module(module_name: str) -> Optional[Any]:
    """Safely import an optional teammate module (e.g., Omer's roots/errors/lu) if present."""
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def run_full_simulation(
    profile: EVProfile,
    dataset: TripDataset,
    modifiers: Optional[RuntimeModifiers] = None,
    config: Optional[SimulationConfig] = None,
) -> SimulationReport:
    """Execute the full EcoRoute numerical pipeline end-to-end with stage timing telemetry."""
    t_all_start = time.perf_counter()
    mod = modifiers or RuntimeModifiers()
    cfg = config or SimulationConfig()
    timings: Dict[str, float] = {}

    # 1. Labs 6-7: Resample uneven telemetry onto uniform grid
    t0 = time.perf_counter()
    resampled = resample_uniform(
        dataset.time_sec,
        dataset.speed_kmh,
        dt=cfg.dt_resample,
        method=cfg.interp_method,
        window=cfg.interp_window,
        clamp_non_negative=True,
    )
    t_uni = list(resampled.query_x)
    v_uni = list(resampled.value)
    timings["interpolation_ms"] = (time.perf_counter() - t0) * 1000.0

    # 2. Lab 8: Numerical differentiation for acceleration a(t) = dv/dt
    t0 = time.perf_counter()
    diff_res = differentiate_series(t_uni, v_uni, order=cfg.diff_order, input_unit="kmh")
    timings["differentiation_ms"] = (time.perf_counter() - t0) * 1000.0

    # 3. EV Longitudinal Power Physics Model
    t0 = time.perf_counter()
    power = compute_power_profile(
        profile=profile,
        t=t_uni,
        speed_kmh=v_uni,
        accel_ms2=diff_res.values,
        modifiers=mod,
    )
    timings["physics_ms"] = (time.perf_counter() - t0) * 1000.0

    # 4. Labs 9-10: Numerical Integration (Trapezoidal, Simpson 1/3, Simpson 3/8, Unequal)
    t0 = time.perf_counter()
    int_rows = compare_integration_methods(
        t_uniform=power.t,
        speed_uniform_kmh=power.speed_kmh,
        p_batt_uniform_kw=power.p_batt_kw,
        t_raw=dataset.time_sec,
        speed_raw_kmh=dataset.speed_kmh,
        p_regen_uniform_kw=power.p_regen_kw,
    )
    primary_int = next(
        (r for r in int_rows if r["method"] == cfg.integration_method),
        int_rows[1],  # fallback to Simpson's 1/3
    )
    timings["integration_ms"] = (time.perf_counter() - t0) * 1000.0

    # 5. Labs 11-12: Battery SoC ODE Benchmark (Euler, Improved Euler, RK2, RK3, RK4)
    t0 = time.perf_counter()
    trip_duration = t_uni[-1] - t_uni[0]
    safe_ode_h = min(cfg.ode_step_h, max(0.5, trip_duration / 4.0))
    ode_bench = benchmark_ode_solvers(
        t_grid=power.t,
        p_batt_kw=power.p_batt_kw,
        battery_capacity_kwh=profile.battery_capacity_kwh,
        initial_soc_pct=cfg.initial_soc_pct,
        step_h=safe_ode_h,
        soc_voltage_sag_coeff=cfg.soc_voltage_sag_coeff,
    )
    primary_ode: ODEResult = ode_bench["results"].get(cfg.ode_method, ode_bench["results"]["rk4"])
    soc_sampler = make_power_interpolator(primary_ode.t, primary_ode.y, repeat_cycle=False)
    soc_on_uniform = [soc_sampler(tv) for tv in t_uni]
    timings["ode_ms"] = (time.perf_counter() - t0) * 1000.0

    # 6. Projected Depletion Time & Remaining Range (using repeating-cycle estimate)
    t0 = time.perf_counter()
    depletion_sec = estimate_depletion_horizon_sec(
        t_grid=power.t,
        p_batt_kw=power.p_batt_kw,
        battery_capacity_kwh=profile.battery_capacity_kwh,
        initial_soc_pct=cfg.initial_soc_pct,
    )
    final_soc = primary_ode.y[-1]
    wh_per_km = primary_int.get("wh_per_km")
    if wh_per_km and wh_per_km > 0.0:
        remaining_kwh = profile.battery_capacity_kwh * (max(0.0, final_soc) / 100.0)
        remaining_range_km: Optional[float] = (remaining_kwh * 1000.0) / wh_per_km
    else:
        remaining_range_km = None

    # Optional plug-in hook for Omer's Labs 4-5 Root-Finding module if merged
    optional_roots: Optional[Dict[str, Any]] = None
    roots_mod = _try_optional_module("ecoroute_core.roots")
    if roots_mod is not None and depletion_sec is not None and hasattr(roots_mod, "bisection"):
        proj_end = max(trip_duration, depletion_sec * 1.25)
        proj_h = max(1.0, proj_end / 400.0)
        proj_ode = simulate_battery_soc(
            t_grid=power.t,
            p_batt_kw=power.p_batt_kw,
            battery_capacity_kwh=profile.battery_capacity_kwh,
            initial_soc_pct=cfg.initial_soc_pct,
            method="rk4",
            step_h=proj_h,
            t_end=proj_end,
            repeat_cycle=True,
            soc_voltage_sag_coeff=cfg.soc_voltage_sag_coeff,
        )
        proj_soc_fn = make_power_interpolator(proj_ode.t, proj_ode.y, repeat_cycle=False)
        if proj_soc_fn(proj_ode.t[0]) > 0.0 and proj_soc_fn(proj_ode.t[-1]) <= 0.0:
            try:
                bis_res = roots_mod.bisection(proj_soc_fn, proj_ode.t[0], proj_ode.t[-1], tol=cfg.root_tol)
                if getattr(bis_res, "converged", False):
                    depletion_sec = float(bis_res.root)
                optional_roots = {"bisection_zero": bis_res}
            except Exception:
                optional_roots = None
    timings["depletion_ms"] = (time.perf_counter() - t0) * 1000.0

    # 7. Lab 13: Golden Section Search for Optimal Eco-Cruising Speed
    t0 = time.perf_counter()
    opt_res = find_optimal_cruising_speed(
        profile=profile,
        v_min_kmh=cfg.opt_v_min_kmh,
        v_max_kmh=cfg.opt_v_max_kmh,
        tol=cfg.opt_tol,
        modifiers=mod,
        verify_with_evt=cfg.verify_opt_with_evt,
    )
    timings["optimization_ms"] = (time.perf_counter() - t0) * 1000.0

    # 8. Optional plug-in hook for Omer's Lab 2 Error Propagation (default 2.0% nominal sensor budget)
    optional_errors: Optional[Dict[str, Any]] = None
    propagated_error_pct = 2.0
    errors_mod = _try_optional_module("ecoroute_core.errors")
    if errors_mod is not None and hasattr(errors_mod, "propagate_range_uncertainty"):
        try:
            optional_errors = errors_mod.propagate_range_uncertainty(
                range_km=remaining_range_km or opt_res["max_range_km"],
                speed_err_pct=1.0,
                voltage_err_pct=1.0,
                capacity_err_pct=1.4,
            )
            if isinstance(optional_errors, dict) and "relative_error_pct" in optional_errors:
                propagated_error_pct = float(optional_errors["relative_error_pct"])
        except Exception:
            optional_errors = None

    elapsed_total = time.perf_counter() - t_all_start

    return SimulationReport(
        profile=profile,
        modifiers=mod,
        dataset=dataset,
        config=cfg,
        resampled=resampled,
        t_uniform=t_uni,
        v_uniform_kmh=v_uni,
        differentiation=diff_res,
        power=power,
        integration_comparison=int_rows,
        primary_integration=primary_int,
        ode_benchmark=ode_bench,
        primary_ode=primary_ode,
        soc_on_uniform_grid=soc_on_uniform,
        optimization=opt_res,
        projected_depletion_sec=depletion_sec,
        projected_remaining_range_km=remaining_range_km,
        propagated_error_pct=propagated_error_pct,
        elapsed_total_sec=elapsed_total,
        optional_roots=optional_roots,
        optional_errors=optional_errors,
        stage_timings_ms=timings,
    )


def save_simulation_to_db(db: EcoRouteDB, report: SimulationReport) -> Tuple[int, int]:
    """Persist a completed SimulationReport (trip, telemetry, and run summary) into SQLite.

    Returns:
        Tuple ``(trip_id, run_id)``.
    """
    profile_row = db.get_ev_profile_by_name(report.profile.name)
    if profile_row is None:
        profile_id = db.create_ev_profile(
            name=report.profile.name,
            battery_capacity_kwh=report.profile.battery_capacity_kwh,
            mass_kg=report.profile.mass_kg,
            drag_coeff=report.profile.drag_coeff,
            frontal_area_m2=report.profile.frontal_area_m2,
            rolling_resistance=report.profile.rolling_resistance,
            drive_efficiency=report.profile.drive_efficiency,
            regen_efficiency=report.profile.regen_efficiency,
            ac_power_kw=report.profile.ac_power_kw,
        )
    else:
        profile_id = int(profile_row["profile_id"])

    trip_id = db.create_driving_trip(
        profile_id=profile_id,
        trip_name=report.dataset.trip_name,
        source_filename=report.dataset.source_filename,
        raw_point_count=report.dataset.raw_point_count,
        duration_sec=report.dataset.duration_sec,
    )

    # Save raw points + interpolated points
    raw_records = report.dataset.to_telemetry_records()
    interp_records = [
        {
            "time_sec": t_val,
            "speed_kmh": v_val,
            "acceleration_ms2": a_val,
            "power_kw": p_val,
            "is_interpolated": 1,
        }
        for t_val, v_val, a_val, p_val in zip(
            report.t_uniform,
            report.v_uniform_kmh,
            report.differentiation.values,
            report.power.p_batt_kw,
        )
    ]
    db.insert_telemetry_points(trip_id, raw_records)
    db.insert_telemetry_points(trip_id, interp_records)

    interp_tag = (
        f"{report.config.interp_method}_windowed"
        if report.config.interp_window is not None
        else f"{report.config.interp_method}_global"
    )
    run_id = db.create_simulation_run(
        trip_id=trip_id,
        interpolation_method=interp_tag,
        integration_method=report.primary_integration["method"],
        ode_method=report.primary_ode.method,
        root_method=report.config.root_method,
        step_size_h=report.primary_ode.step_h,
        total_distance_km=float(report.primary_integration["distance_km"]),
        total_energy_kwh=float(report.primary_integration["net_energy_kwh"] or 0.0),
        initial_soc_pct=float(report.config.initial_soc_pct),
        final_soc_pct=float(report.primary_ode.y[-1]),
        depletion_time_sec=report.projected_depletion_sec,
        optimal_speed_kmh=float(report.optimization["optimal_speed_kmh"]),
        max_range_km=float(report.optimization["max_range_km"]),
        propagated_error_pct=float(report.propagated_error_pct),
    )
    return trip_id, run_id


def export_telemetry_csv(report: SimulationReport) -> str:
    """Export processed uniform telemetry (time, speed, acceleration, power, SoC) as CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "time_sec",
            "speed_kmh",
            "acceleration_ms2",
            "p_aero_kw",
            "p_roll_kw",
            "p_inertia_kw",
            "p_regen_kw",
            "p_ac_kw",
            "p_batt_kw",
            "soc_pct",
        ]
    )
    for i in range(len(report.t_uniform)):
        writer.writerow(
            [
                f"{report.t_uniform[i]:.3f}",
                f"{report.v_uniform_kmh[i]:.4f}",
                f"{report.differentiation.values[i]:.5f}",
                f"{report.power.p_aero_kw[i]:.5f}",
                f"{report.power.p_roll_kw[i]:.5f}",
                f"{report.power.p_inertia_kw[i]:.5f}",
                f"{report.power.p_regen_kw[i]:.5f}",
                f"{report.power.p_ac_kw[i]:.5f}",
                f"{report.power.p_batt_kw[i]:.5f}",
                f"{report.soc_on_uniform_grid[i]:.5f}",
            ]
        )
    return buf.getvalue()


def export_markdown_report(report: SimulationReport) -> str:
    """Export a formatted Markdown summary report of all EcoRoute numerical outputs (FR-14.3)."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pi = report.primary_integration
    opt = report.optimization
    depl_min = (
        f"{report.projected_depletion_sec / 60.0:.2f} min ({report.projected_depletion_sec:.1f} s)"
        if report.projected_depletion_sec is not None
        else "N/A (net power <= 0)"
    )
    rem_range = (
        f"{report.projected_remaining_range_km:.2f} km (+/- {report.propagated_error_pct:.2f}%)"
        if report.projected_remaining_range_km is not None
        else "N/A"
    )

    lines: List[str] = [
        "# EcoRoute — EV Battery & Range Simulation Report",
        f"**Generated:** {now_utc}  ",
        f"**Vehicle Profile:** {report.profile.name} ({report.profile.battery_capacity_kwh:.1f} kWh, {report.power.effective_mass_kg:.0f} kg eff. mass, AC {report.power.effective_ac_kw:.2f} kW)  ",
        f"**Drive Cycle:** {report.dataset.trip_name} (`{report.dataset.source_filename}`, {report.dataset.raw_point_count} raw points, {report.dataset.duration_sec:.1f} s)  ",
        f"**Pipeline Runtime:** {report.elapsed_total_sec * 1000.0:.1f} ms",
        "",
        "## 1. Key Performance Summary",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Total Distance ({pi['label']}) | {pi['distance_km']:.4f} km |",
        f"| Net Battery Energy Used | {pi['net_energy_kwh']:.5f} kWh |",
        f"| Regenerative Energy Recovered | {pi['regen_energy_kwh']:.5f} kWh ({report.power.braking_recovery_pct:.1f}% braking recovery) |",
        f"| Average Energy Efficiency | {pi['wh_per_km']:.2f} Wh/km |",
        f"| Initial -> Final Battery SoC ({report.primary_ode.method.upper()}) | {report.config.initial_soc_pct:.2f}% -> {report.primary_ode.y[-1]:.4f}% |",
        f"| Projected Depletion Time (SoC = 0%) | {depl_min} |",
        f"| Projected Remaining Range | {rem_range} |",
        f"| Optimal Eco-Cruising Speed (Lab 13) | {opt['optimal_speed_kmh']:.2f} km/h ({opt['min_wh_per_km']:.2f} Wh/km, Max Range {opt['max_range_km']:.1f} km) |",
        "",
        "## 2. Numerical Integration Comparison (Labs 9-10)",
        "| Method | Intervals | Distance (km) | Net Energy (kWh) | Wh/km | Fallback |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in report.integration_comparison:
        net_e = f"{row['net_energy_kwh']:.5f}" if row["net_energy_kwh"] is not None else "-"
        wh_km = f"{row['wh_per_km']:.2f}" if row["wh_per_km"] is not None else "-"
        fb = "Yes" if row["fallback_used"] else "No"
        lines.append(
            f"| {row['label']} | {row['num_intervals']} | {row['distance_km']:.5f} | {net_e} | {wh_km} | {fb} |"
        )

    lines.extend(
        [
            "",
            f"## 3. Battery SoC ODE Solver Benchmark (Labs 11-12, h = {report.ode_benchmark['step_h']:.2f} s)",
            "| Solver | Order | Steps | Evals | Final SoC (%) | Abs Err vs Fine RK4 | Runtime (ms) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for row in report.ode_benchmark["summary_rows"]:
        lines.append(
            f"| {row['label']} | O(h^{row['order']}) | {row['num_steps']} | {row['function_evals']} "
            f"| {row['final_soc_pct']:.6f} | {row['final_abs_error']:.2e} | {row['elapsed_ms']:.3f} |"
        )

    lines.extend(
        [
            "",
            "## 4. Golden Section Eco-Speed Optimization (Lab 13)",
            f"- **Optimal Cruising Speed ($v^*$):** `{opt['optimal_speed_kmh']:.4f} km/h`",
            f"- **Minimum Consumption:** `{opt['min_wh_per_km']:.3f} Wh/km`",
            f"- **Maximum Full-Battery Range:** `{opt['max_range_km']:.2f} km`",
            f"- **Golden Section Iterations:** `{opt['min_wh_result'].iterations}`",
        ]
    )
    if opt.get("abs_diff_vs_evt_kmh") is not None:
        lines.append(
            f"- **SymPy EVT Cross-Verification $|v^*_{{\\text{{GSS}}}} - v^*_{{\\text{{EVT}}}}|$:** `{opt['abs_diff_vs_evt_kmh']:.2e} km/h`"
        )

    return "\n".join(lines) + "\n"
