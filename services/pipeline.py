"""End-to-end EcoRoute simulation pipeline orchestrator, DB persister, and report exporter.

Unified integration of all 3 team members' work (Maaz + Hamza + Omer):
  Irregular CSV -> Labs 6-7 Interpolation -> Lab 8 Differentiation -> EV Power Physics
  -> Labs 9-10 Integration -> Labs 11-12 Battery SoC ODEs -> Labs 4-5 Depletion Root-Finders
  -> Lab 13 Golden Section Optimizer -> Labs 2-3 Sensor Error Propagation & EVT/IVT/MVT

Supports both:
- Maaz's typed `SimulationReport` / `SimulationConfig` / `save_simulation_to_db` /
  `export_markdown_report` API (used by `tests/test_maaz_modules.py`)
- Dict-style access and `export_summary_markdown` (used seamlessly by the 7-page dashboard)
"""

from __future__ import annotations

import csv
import io
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

from database.db import EcoRouteDB
from ecoroute_core.calculus import discrete_trip_evt, discrete_trip_mvt
from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.errors import propagate_ev_range_uncertainty
from ecoroute_core.integration import compare_integration_methods
from ecoroute_core.interpolation import resample_uniform
from ecoroute_core.ode import (
    benchmark_ode_solvers,
    estimate_depletion_horizon_sec,
    make_power_interpolator,
)
from ecoroute_core.optimization import find_optimal_cruising_speed
from ecoroute_core.roots import benchmark_soc_root_finders
from ecoroute_core.types import (
    DifferentiationResult,
    InterpolationResult,
    ODEResult,
    RangeUncertaintyResult,
)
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
    soc_voltage_sag_coeff: float = 0.0
    root_method: str = "newton_raphson"
    root_tol: float = 1e-6
    opt_v_min_kmh: float = 15.0
    opt_v_max_kmh: float = 160.0
    opt_tol: float = 1e-5
    verify_opt_with_evt: bool = True
    dv_kmh: float = 1.0
    dV_volt: float = 2.0
    dE_kwh: float = 0.5
    pack_voltage_v: float = 350.0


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
    roots_empty: Dict[str, Any] = field(default_factory=dict)
    roots_reserve_15: Dict[str, Any] = field(default_factory=dict)
    range_uncertainty: Optional[RangeUncertaintyResult] = None
    evt_power: Optional[Dict[str, Any]] = None
    evt_speed: Optional[Dict[str, Any]] = None
    mvt_accel: Optional[Dict[str, Any]] = None
    optional_roots: Optional[Dict[str, Any]] = None
    optional_errors: Optional[Dict[str, Any]] = None
    stage_timings_ms: Dict[str, float] = field(default_factory=dict)


def run_full_simulation(
    profile: EVProfile,
    dataset: TripDataset,
    modifiers: Optional[RuntimeModifiers] = None,
    config: Optional[SimulationConfig] = None,
) -> SimulationReport:
    """Execute the full EcoRoute Labs 2-13 numerical pipeline with stage timing telemetry."""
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
        int_rows[1],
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
    ref_ode = ode_bench["reference"]
    ref_sampler = make_power_interpolator(ref_ode.t, ref_ode.y, repeat_cycle=False)
    ref_soc_uniform = [ref_sampler(tv) for tv in t_uni]
    timings["ode_ms"] = (time.perf_counter() - t0) * 1000.0

    # 6. Labs 4-5: Exact 0% Depletion & 15% Reserve Root-Finding (all 4 methods)
    t0 = time.perf_counter()
    roots_0 = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=ref_soc_uniform,
        speed_kmh_series=power.speed_kmh,
        target_soc=0.0,
        tol=cfg.root_tol,
        allow_cycle_projection=True,
    )
    roots_15 = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=ref_soc_uniform,
        speed_kmh_series=power.speed_kmh,
        target_soc=15.0,
        tol=cfg.root_tol,
        allow_cycle_projection=True,
    )
    depletion_sec = roots_0.get("consensus_time_sec") or estimate_depletion_horizon_sec(
        t_grid=power.t,
        p_batt_kw=power.p_batt_kw,
        battery_capacity_kwh=profile.battery_capacity_kwh,
        initial_soc_pct=cfg.initial_soc_pct,
    )
    remaining_range_km = roots_0.get("consensus_range_km")
    if remaining_range_km is None:
        final_soc = primary_ode.y[-1]
        wh_per_km = primary_int.get("wh_per_km")
        if wh_per_km and wh_per_km > 0.0:
            remaining_kwh = profile.battery_capacity_kwh * (max(0.0, final_soc) / 100.0)
            remaining_range_km = (remaining_kwh * 1000.0) / wh_per_km
    timings["roots_ms"] = (time.perf_counter() - t0) * 1000.0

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

    # 8. Lab 2: EV Sensor Uncertainty Propagation -> Range Confidence Interval
    t0 = time.perf_counter()
    mean_speed = sum(v_uni) / len(v_uni) if v_uni else 0.0
    net_kwh = float(primary_int["net_energy_kwh"])
    dist_km = float(primary_int["distance_km"])
    range_unc: Optional[RangeUncertaintyResult] = None
    propagated_error_pct = 0.0
    if net_kwh > 1e-9 and dist_km > 1e-9 and mean_speed > 1e-9:
        range_unc = propagate_ev_range_uncertainty(
            distance_km=dist_km,
            net_energy_kwh=net_kwh,
            battery_capacity_kwh=profile.battery_capacity_kwh,
            mean_speed_kmh=mean_speed,
            pack_voltage_v=cfg.pack_voltage_v,
            dv_kmh=cfg.dv_kmh,
            dV_volt=cfg.dV_volt,
            dE_kwh=cfg.dE_kwh,
            initial_soc_pct=cfg.initial_soc_pct,
        )
        propagated_error_pct = range_unc.relative_uncertainty_pct

    # 9. Lab 3: Discrete Trip EVT (Power & Speed) and MVT (Acceleration)
    evt_power = discrete_trip_evt(power.t, power.p_batt_kw, label="Net Battery Power (kW)")
    evt_speed = discrete_trip_evt(power.t, power.speed_kmh, label="Vehicle Speed (km/h)")
    mvt_accel = discrete_trip_mvt(power.t, power.speed_kmh, diff_res.values)
    timings["errors_calculus_ms"] = (time.perf_counter() - t0) * 1000.0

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
        roots_empty=roots_0,
        roots_reserve_15=roots_15,
        range_uncertainty=range_unc,
        evt_power=evt_power,
        evt_speed=evt_speed,
        mvt_accel=mvt_accel,
        optional_roots=roots_0["results"],
        optional_errors={"range_uncertainty": range_unc},
        stage_timings_ms=timings,
    )


def report_to_dict(report: SimulationReport) -> Dict[str, Any]:
    """Convert a typed ``SimulationReport`` to the UI context dictionary format."""
    return {
        "report": report,
        "dataset": report.dataset,
        "profile": report.profile,
        "modifiers": report.modifiers,
        "initial_soc_pct": report.config.initial_soc_pct,
        "dt": report.config.dt_resample,
        "interp_method": report.config.interp_method,
        "diff_order": report.config.diff_order,
        "ode_step_h": report.config.ode_step_h,
        "root_tol": report.config.root_tol,
        "t_uniform": report.t_uniform,
        "v_uniform_kmh": report.v_uniform_kmh,
        "resampled": report.resampled,
        "differentiation": report.differentiation,
        "power": report.power,
        "integration_rows": report.integration_comparison,
        "primary_integration": report.primary_integration,
        "ode_benchmark": report.ode_benchmark,
        "rk4_result": report.ode_benchmark["results"]["rk4"],
        "roots_empty": report.roots_empty,
        "roots_reserve_15": report.roots_reserve_15,
        "eco_optimization": report.optimization,
        "range_uncertainty": report.range_uncertainty,
        "evt_power": report.evt_power,
        "evt_speed": report.evt_speed,
        "mvt_accel": report.mvt_accel,
        "elapsed_sec": report.elapsed_total_sec,
        "stage_timings_ms": report.stage_timings_ms,
    }


def save_simulation_to_db(db: EcoRouteDB, report: SimulationReport) -> Tuple[int, int]:
    """Persist a completed SimulationReport (trip, telemetry, and run summary) into SQLite."""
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


def export_telemetry_csv(report: Union[SimulationReport, Dict[str, Any]]) -> str:
    """Export processed uniform telemetry (time, speed, acceleration, power, SoC) as CSV text."""
    rep: SimulationReport = report["report"] if isinstance(report, dict) else report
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
    for i in range(len(rep.t_uniform)):
        writer.writerow(
            [
                f"{rep.t_uniform[i]:.3f}",
                f"{rep.v_uniform_kmh[i]:.4f}",
                f"{rep.differentiation.values[i]:.5f}",
                f"{rep.power.p_aero_kw[i]:.5f}",
                f"{rep.power.p_roll_kw[i]:.5f}",
                f"{rep.power.p_inertia_kw[i]:.5f}",
                f"{rep.power.p_regen_kw[i]:.5f}",
                f"{rep.power.p_ac_kw[i]:.5f}",
                f"{rep.power.p_batt_kw[i]:.5f}",
                f"{rep.soc_on_uniform_grid[i]:.5f}",
            ]
        )
    return buf.getvalue()


def export_markdown_report(report: Union[SimulationReport, Dict[str, Any]]) -> str:
    """Export a formatted Markdown summary report of all EcoRoute numerical outputs (FR-14.3)."""
    rep: SimulationReport = report["report"] if isinstance(report, dict) else report
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pi = rep.primary_integration
    opt = rep.optimization
    r0 = rep.roots_empty
    r15 = rep.roots_reserve_15
    unc = rep.range_uncertainty

    depl_min = (
        f"{rep.projected_depletion_sec / 60.0:.2f} min ({rep.projected_depletion_sec:.1f} s)"
        if rep.projected_depletion_sec is not None
        else "N/A (net power <= 0)"
    )
    res15_str = (
        f"{r15['consensus_time_sec'] / 60.0:.2f} min ({r15['consensus_range_km']:.1f} km)"
        if r15.get("consensus_time_sec") is not None and r15.get("consensus_range_km") is not None
        else "N/A"
    )
    rem_range = (
        f"{unc.nominal_range_km:.2f} +/- {unc.delta_range_km:.2f} km ({unc.relative_uncertainty_pct:.2f}%)"
        if unc is not None
        else (f"{rep.projected_remaining_range_km:.2f} km" if rep.projected_remaining_range_km is not None else "N/A")
    )

    lines: List[str] = [
        "# EcoRoute — EV Battery & Range Simulation Report",
        f"**Generated:** {now_utc}  ",
        f"**Vehicle Profile:** {rep.profile.name} ({rep.profile.battery_capacity_kwh:.1f} kWh, {rep.power.effective_mass_kg:.0f} kg eff. mass, AC {rep.power.effective_ac_kw:.2f} kW)  ",
        f"**Drive Cycle:** {rep.dataset.trip_name} (`{rep.dataset.source_filename}`, {rep.dataset.raw_point_count} raw points, {rep.dataset.duration_sec:.1f} s)  ",
        f"**Pipeline Runtime:** {rep.elapsed_total_sec * 1000.0:.1f} ms",
        "",
        "## 1. Key Performance Summary",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Total Distance ({pi['label']}) | {pi['distance_km']:.4f} km |",
        f"| Net Battery Energy Used | {pi['net_energy_kwh']:.5f} kWh |",
        f"| Regenerative Energy Recovered | {pi['regen_energy_kwh']:.5f} kWh ({rep.power.braking_recovery_pct:.1f}% braking recovery) |",
        f"| Average Energy Efficiency | {pi['wh_per_km']:.2f} Wh/km |",
        f"| Initial -> Final Battery SoC ({rep.primary_ode.method.upper()}) | {rep.config.initial_soc_pct:.2f}% -> {rep.primary_ode.y[-1]:.4f}% |",
        f"| Projected Depletion Time (SoC = 0%) | {depl_min} |",
        f"| Projected 15% Reserve Threshold | {res15_str} |",
        f"| Sensor-Propagated Range Bounds (Lab 2) | {rem_range} |",
        f"| Optimal Eco-Cruising Speed (Lab 13) | {opt['optimal_speed_kmh']:.2f} km/h ({opt['min_wh_per_km']:.2f} Wh/km, Max Range {opt['max_range_km']:.1f} km) |",
        "",
        "## 2. Numerical Integration Comparison (Labs 9-10)",
        "| Method | Intervals | Distance (km) | Net Energy (kWh) | Wh/km | Fallback |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in rep.integration_comparison:
        net_e = f"{row['net_energy_kwh']:.5f}" if row["net_energy_kwh"] is not None else "-"
        wh_km = f"{row['wh_per_km']:.2f}" if row["wh_per_km"] is not None else "-"
        fb = "Yes" if row["fallback_used"] else "No"
        lines.append(
            f"| {row['label']} | {row['num_intervals']} | {row['distance_km']:.5f} | {net_e} | {wh_km} | {fb} |"
        )

    lines.extend(
        [
            "",
            f"## 3. Battery SoC ODE Solver Benchmark (Labs 11-12, h = {rep.ode_benchmark['step_h']:.2f} s)",
            "| Solver | Order | Steps | Evals | Final SoC (%) | Abs Err vs Fine RK4 | Runtime (ms) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for row in rep.ode_benchmark["summary_rows"]:
        lines.append(
            f"| {row['label']} | O(h^{row['order']}) | {row['num_steps']} | {row['function_evals']} "
            f"| {row['final_soc_pct']:.6f} | {row['final_abs_error']:.2e} | {row['elapsed_ms']:.3f} |"
        )

    if r0.get("summary_rows"):
        lines.extend(
            [
                "",
                "## 4. Depletion Root-Finding Convergence (Labs 4-5, SoC = 0%)",
                "| Method | Converged | Time (min) | Range (km) | Iterations | Final |f(t*)| |",
                "| :--- | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for row in r0["summary_rows"]:
            t_min = f"{row['root_time_min']:.2f}" if row["root_time_min"] is not None else "-"
            r_km = f"{row['predicted_range_km']:.2f}" if row["predicted_range_km"] is not None else "-"
            res_s = f"{row['final_residual']:.2e}" if row["final_residual"] is not None else "-"
            lines.append(
                f"| {row['method']} | {'Yes' if row['converged'] else 'No'} | {t_min} | {r_km} | {row['iterations']} | {res_s} |"
            )

    lines.extend(
        [
            "",
            "## 5. Golden Section Eco-Speed Optimization (Lab 13)",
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


# Alias for backward compatibility with dashboard export buttons
export_summary_markdown = export_markdown_report
