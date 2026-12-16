"""End-to-end EcoRoute numerical simulation orchestrator & report exporter.

Connects all 4 architecture layers cleanly (SRS Section 2.1, NFR-01, FR-14):
  Irregular CSV -> Labs 6-7 Interpolation -> Lab 8 Differentiation -> EV Power Physics
  -> Labs 9-10 Integration -> Labs 11-12 SoC ODEs -> Labs 4-5 Depletion Root-Finders
  -> Lab 13 Eco-Speed Optimizer -> Labs 2-3 Error Propagation & EVT/IVT/MVT
"""

from __future__ import annotations

import csv
import io
import time
from typing import Any, Dict, Optional

from ecoroute_core.calculus import discrete_trip_evt, discrete_trip_mvt
from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.errors import propagate_ev_range_uncertainty
from ecoroute_core.integration import compare_integration_methods
from ecoroute_core.interpolation import resample_uniform
from ecoroute_core.ode import benchmark_soc_ode_solvers
from ecoroute_core.optimization import optimize_eco_cruising_speed
from ecoroute_core.roots import benchmark_soc_root_finders
from physics.ev_model import (
    EVProfile,
    RuntimeModifiers,
    compute_power_profile,
    steady_state_range_km,
    steady_state_wh_per_km,
)
from services.csv_loader import TripDataset


def run_full_simulation(
    dataset: TripDataset,
    profile: EVProfile,
    modifiers: Optional[RuntimeModifiers] = None,
    initial_soc_pct: float = 90.0,
    dt: float = 1.0,
    interp_method: str = "divided_diff",
    diff_order: int = 3,
    ode_step_h: float = 5.0,
    root_tol: float = 1e-6,
    dv_kmh: float = 1.0,
    dV_volt: float = 2.0,
    dE_kwh: float = 0.5,
    pack_voltage_v: float = 350.0,
) -> Dict[str, Any]:
    """Execute the full Labs 2-13 pipeline on a validated drive cycle and return structured results."""
    t_start = time.perf_counter()
    mod = modifiers or RuntimeModifiers()

    # 1. Labs 6-7: Resample irregular timestamps onto uniform grid
    resampled = resample_uniform(
        dataset.time_sec,
        dataset.speed_kmh,
        dt=dt,
        method=interp_method,
        window=4,
        clamp_non_negative=True,
    )
    t_uni = list(resampled.query_x)
    v_uni = list(resampled.value)

    # 2. Lab 8: Acceleration dv/dt
    diff = differentiate_series(t_uni, v_uni, order=diff_order, input_unit="kmh")

    # 3. EV Longitudinal Power Physics
    power = compute_power_profile(profile, t_uni, v_uni, diff.values, modifiers=mod)

    # 4. Labs 9-10: 4-Method Numerical Integration
    integ_rows = compare_integration_methods(
        t_uniform=power.t,
        speed_uniform_kmh=power.speed_kmh,
        p_batt_uniform_kw=power.p_batt_kw,
        t_raw=dataset.time_sec,
        speed_raw_kmh=dataset.speed_kmh,
        p_regen_uniform_kw=power.p_regen_kw,
    )
    simpson = integ_rows[1]  # Simpson's 1/3 reference

    # 5. Labs 11-12: Battery SoC ODEs
    ode_bench = benchmark_soc_ode_solvers(
        t_grid=power.t,
        p_batt_kw=power.p_batt_kw,
        battery_capacity_kwh=profile.battery_capacity_kwh,
        initial_soc_pct=initial_soc_pct,
        step_h=ode_step_h,
    )
    rk4_res = ode_bench["results"]["rk4"]
    ref_ode = ode_bench["reference"]

    # 6. Labs 4-5: Depletion (0%) and Charging Reserve (15%) Root-Finders
    roots_0 = benchmark_soc_root_finders(
        t_series=ref_ode.t,
        soc_series=ref_ode.y,
        speed_kmh_series=None,
        target_soc=0.0,
        tol=root_tol,
        allow_cycle_projection=True,
    )
    # Use uniform grid + RK4 interpolated onto power.t for accurate distance mapping
    roots_0_dist = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=[
            _interp_1d(ref_ode.t, ref_ode.y, ti) for ti in power.t
        ],
        speed_kmh_series=power.speed_kmh,
        target_soc=0.0,
        tol=root_tol,
        allow_cycle_projection=True,
    )
    roots_15_dist = benchmark_soc_root_finders(
        t_series=power.t,
        soc_series=[
            _interp_1d(ref_ode.t, ref_ode.y, ti) for ti in power.t
        ],
        speed_kmh_series=power.speed_kmh,
        target_soc=15.0,
        tol=root_tol,
        allow_cycle_projection=True,
    )

    # 7. Lab 13: Optimal Eco-Cruising Speed
    eco_opt = optimize_eco_cruising_speed(
        wh_per_km_fn=lambda v: steady_state_wh_per_km(profile, v, modifiers=mod),
        range_km_fn=lambda v: steady_state_range_km(profile, v, modifiers=mod),
        v_min_kmh=15.0,
        v_max_kmh=160.0,
        tol=1e-5,
    )

    # 8. Lab 2: Sensor Uncertainty Propagation
    mean_speed = sum(v_uni) / len(v_uni) if v_uni else 1.0
    net_kwh = float(simpson["net_energy_kwh"])
    dist_km = float(simpson["distance_km"])
    range_unc = None
    if net_kwh > 1e-9 and dist_km > 1e-9 and mean_speed > 1e-9:
        range_unc = propagate_ev_range_uncertainty(
            distance_km=dist_km,
            net_energy_kwh=net_kwh,
            battery_capacity_kwh=profile.battery_capacity_kwh,
            mean_speed_kmh=mean_speed,
            pack_voltage_v=pack_voltage_v,
            dv_kmh=dv_kmh,
            dV_volt=dV_volt,
            dE_kwh=dE_kwh,
            initial_soc_pct=initial_soc_pct,
        )

    # 9. Lab 3: Discrete Trip EVT (Power & Speed) and MVT (Acceleration)
    evt_power = discrete_trip_evt(power.t, power.p_batt_kw, label="Net Battery Power (kW)")
    evt_speed = discrete_trip_evt(power.t, power.speed_kmh, label="Vehicle Speed (km/h)")
    mvt_accel = discrete_trip_mvt(power.t, power.speed_kmh, diff.values)

    elapsed_sec = time.perf_counter() - t_start

    return {
        "dataset": dataset,
        "profile": profile,
        "modifiers": mod,
        "initial_soc_pct": float(initial_soc_pct),
        "dt": float(dt),
        "interp_method": interp_method,
        "diff_order": int(diff_order),
        "ode_step_h": float(ode_step_h),
        "root_tol": float(root_tol),
        "t_uniform": t_uni,
        "v_uniform_kmh": v_uni,
        "resampled": resampled,
        "differentiation": diff,
        "power": power,
        "integration_rows": integ_rows,
        "primary_integration": simpson,
        "ode_benchmark": ode_bench,
        "rk4_result": rk4_res,
        "roots_empty": roots_0_dist,
        "roots_reserve_15": roots_15_dist,
        "roots_empty_ref": roots_0,
        "eco_optimization": eco_opt,
        "range_uncertainty": range_unc,
        "evt_power": evt_power,
        "evt_speed": evt_speed,
        "mvt_accel": mvt_accel,
        "elapsed_sec": elapsed_sec,
    }


def _interp_1d(xs: list[float], ys: list[float], x_q: float) -> float:
    if x_q <= xs[0]:
        return ys[0]
    if x_q >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 2
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid + 1] < x_q:
            lo = mid + 1
        else:
            hi = mid
    frac = (x_q - xs[lo]) / (xs[lo + 1] - xs[lo])
    return ys[lo] + frac * (ys[lo + 1] - ys[lo])


def export_telemetry_csv(sim: Dict[str, Any]) -> str:
    """Export processed 1-second telemetry (t, speed, accel, power, SoC) as CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "time_sec",
            "speed_kmh",
            "accel_ms2",
            "p_aero_kw",
            "p_roll_kw",
            "p_inertia_kw",
            "p_regen_kw",
            "p_ac_kw",
            "p_batt_kw",
            "soc_pct",
        ]
    )
    power = sim["power"]
    ref = sim["ode_benchmark"]["reference"]
    for i in range(len(power.t)):
        soc_i = _interp_1d(ref.t, ref.y, power.t[i])
        writer.writerow(
            [
                f"{power.t[i]:.3f}",
                f"{power.speed_kmh[i]:.4f}",
                f"{power.accel_ms2[i]:.5f}",
                f"{power.p_aero_kw[i]:.5f}",
                f"{power.p_roll_kw[i]:.5f}",
                f"{power.p_inertia_kw[i]:.5f}",
                f"{power.p_regen_kw[i]:.5f}",
                f"{power.p_ac_kw[i]:.5f}",
                f"{power.p_batt_kw[i]:.5f}",
                f"{soc_i:.4f}",
            ]
        )
    return buf.getvalue()


def export_summary_markdown(sim: Dict[str, Any]) -> str:
    """Export a clean Markdown simulation benchmark report (SRS FR-14.3)."""
    ds: TripDataset = sim["dataset"]
    profile: EVProfile = sim["profile"]
    pm = sim["primary_integration"]
    eco = sim["eco_optimization"]
    r0 = sim["roots_empty"]
    r15 = sim["roots_reserve_15"]
    unc = sim["range_uncertainty"]
    rk4 = sim["rk4_result"]

    dep_str = (
        f"{r0['consensus_time_sec']:.1f} s ({r0['consensus_time_sec'] / 60.0:.1f} min) / "
        f"{r0['consensus_range_km']:.1f} km"
        if r0["consensus_time_sec"] is not None and r0["consensus_range_km"] is not None
        else "Does not deplete"
    )
    res15_str = (
        f"{r15['consensus_time_sec']:.1f} s ({r15['consensus_time_sec'] / 60.0:.1f} min) / "
        f"{r15['consensus_range_km']:.1f} km"
        if r15["consensus_time_sec"] is not None and r15["consensus_range_km"] is not None
        else "Already below or does not reach 15%"
    )
    unc_str = (
        f"{unc.nominal_range_km:.1f} +/- {unc.delta_range_km:.1f} km ({unc.relative_uncertainty_pct:.2f}%)"
        if unc is not None
        else "N/A"
    )

    lines = [
        f"# EcoRoute Simulation Report — {profile.name}",
        "",
        f"- **Drive Cycle:** {ds.trip_name} (`{ds.source_filename}`, {ds.raw_point_count} raw points, {ds.duration_sec:.1f} s)",
        f"- **Initial SoC:** {sim['initial_soc_pct']:.1f}% -> **Final Cycle SoC (RK4):** {rk4.y[-1]:.2f}%",
        f"- **Compute Time:** {sim['elapsed_sec'] * 1000.0:.1f} ms",
        "",
        "## Key Telemetry & Numerical Benchmarks",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Integrated Distance (Simpson 1/3) | {pm['distance_km']:.3f} km |",
        f"| Net Battery Energy | {pm['net_energy_kwh']:.4f} kWh |",
        f"| Regenerative Energy Recovered | {pm['regen_energy_kwh']:.4f} kWh |",
        f"| Cycle Consumption | {pm['wh_per_km']:.1f} Wh/km |",
        f"| Predicted 0% Depletion | {dep_str} |",
        f"| Predicted 15% Reserve Warning | {res15_str} |",
        f"| Optimal Eco-Cruising Speed (Lab 13) | {eco['optimal_speed_kmh']:.2f} km/h ({eco['min_wh_per_km']:.1f} Wh/km, {eco['max_range_km']:.1f} km max range) |",
        f"| Sensor-Propagated Range Bounds (Lab 2) | {unc_str} |",
        "",
        "## 4-Method Integration Comparison (Labs 9-10)",
        "",
        "| Method | Intervals | Distance (km) | Net Energy (kWh) | Wh/km | Fallback |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in sim["integration_rows"]:
        net_s = f"{row['net_energy_kwh']:.5f}" if row["net_energy_kwh"] is not None else "N/A"
        wh_s = f"{row['wh_per_km']:.1f}" if row["wh_per_km"] is not None else "N/A"
        lines.append(
            f"| {row['label']} | {row['num_intervals']} | {row['distance_km']:.4f} | {net_s} | {wh_s} | {'Yes' if row['fallback_used'] else 'No'} |"
        )
    return "\n".join(lines) + "\n"
