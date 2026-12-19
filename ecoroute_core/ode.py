"""Numerical ODE solvers for Battery State of Charge (SoC) simulation (Labs 11-12).

Unified from Maaz Ahmed's Labs 11-12 implementation and Omer Siddiqui's integration helpers.
Implements SRS Section 3.3, Section 2.4, FR-08.1 - FR-08.3, and NFR-04:
- Exact integer step-count iteration N = round((t_end - t0) / h) eliminating
  floating-point ``while t0 < t`` overshoot bugs.
- Lab 11: Euler's Method (O(h)) & Improved Euler / Predictor-Corrector / Heun (O(h^2)).
- Lab 12: Runge-Kutta 2nd Order (RK2), 3rd Order (RK3), and 4th Order (RK4, O(h^4)).
- Continuous piecewise-linear power interpolation at intermediate Runge-Kutta stages
  (t + h/2, t + h), with optional repeating-cycle projection until depletion.
- Multi-solver benchmarker and step-size truncation error analyzer.
"""

from __future__ import annotations

import bisect
import math
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ecoroute_core.types import ODEResult

ODEFunction = Callable[[float, float], float]


def _validate_ode_inputs(t0: float, y0: float, t_end: float, h: float) -> Tuple[float, float, float, float, int]:
    """Validate ODE initial-value problem parameters and compute exact step count N."""
    t0_f = float(t0)
    y0_f = float(y0)
    t_end_f = float(t_end)
    h_f = float(h)

    if not all(math.isfinite(v) for v in (t0_f, y0_f, t_end_f, h_f)):
        raise ValueError("ODE inputs t0, y0, t_end, and h must all be finite numbers.")
    if h_f <= 0.0:
        raise ValueError(f"ODE step size h must be > 0, got {h_f}.")
    if t_end_f < t0_f:
        raise ValueError(f"t_end ({t_end_f}) must be >= t0 ({t0_f}).")

    span = t_end_f - t0_f
    if span == 0.0:
        return t0_f, y0_f, t_end_f, h_f, 0

    n_steps = max(1, int(round(span / h_f)))
    effective_h = span / n_steps
    return t0_f, y0_f, t_end_f, effective_h, n_steps


def euler(
    f: ODEFunction,
    t0: float,
    y0: float,
    t_end: float,
    h: float,
    clamp_min: Optional[float] = None,
    clamp_max: Optional[float] = None,
) -> ODEResult:
    """Solve y' = f(t, y) using Euler's Method (Lab 11, O(h) global accuracy).

    Formula:
        y_{n+1} = y_n + h * f(t_n, y_n)
    """
    t0_f, y0_f, t_end_f, step_h, n_steps = _validate_ode_inputs(t0, y0, t_end, h)

    t_vals: List[float] = [t0_f]
    y_vals: List[float] = [y0_f]
    y = y0_f
    evals = 0
    first_zero_t: Optional[float] = None

    for i in range(n_steps):
        t_curr = t0_f + i * step_h
        slope = float(f(t_curr, y))
        evals += 1
        y_next = y + step_h * slope

        if first_zero_t is None and y > 0.0 and y_next <= 0.0:
            frac = y / (y - y_next) if (y - y_next) != 0.0 else 0.0
            first_zero_t = t_curr + frac * step_h

        if clamp_min is not None and y_next < clamp_min:
            y_next = clamp_min
        if clamp_max is not None and y_next > clamp_max:
            y_next = clamp_max

        y = y_next
        t_next = t_end_f if i == n_steps - 1 else t0_f + (i + 1) * step_h
        t_vals.append(t_next)
        y_vals.append(y)

    return ODEResult(
        method="euler",
        t=t_vals,
        y=y_vals,
        step_h=step_h,
        num_steps=n_steps,
        metadata={
            "order": 1,
            "requested_h": float(h),
            "function_evals": evals,
            "first_zero_crossing_t": first_zero_t,
        },
    )


def improved_euler(
    f: ODEFunction,
    t0: float,
    y0: float,
    t_end: float,
    h: float,
    clamp_min: Optional[float] = None,
    clamp_max: Optional[float] = None,
) -> ODEResult:
    """Solve y' = f(t, y) using Improved Euler / Predictor-Corrector / Heun's Method (Lab 11, O(h^2)).

    Formulas:
        Predictor: p_y     = y_n + h * f(t_n, y_n)
        Corrector: y_{n+1} = y_n + (h / 2) * (f(t_n, y_n) + f(t_{n+1}, p_y))
    """
    t0_f, y0_f, t_end_f, step_h, n_steps = _validate_ode_inputs(t0, y0, t_end, h)

    t_vals: List[float] = [t0_f]
    y_vals: List[float] = [y0_f]
    predictor_corrections: List[float] = []
    y = y0_f
    evals = 0
    first_zero_t: Optional[float] = None

    for i in range(n_steps):
        t_curr = t0_f + i * step_h
        t_next = t_end_f if i == n_steps - 1 else t0_f + (i + 1) * step_h

        slope_start = float(f(t_curr, y))
        p_y = y + step_h * slope_start
        slope_end = float(f(t_next, p_y))
        evals += 2

        y_next = y + 0.5 * step_h * (slope_start + slope_end)
        predictor_corrections.append(abs(y_next - p_y))

        if first_zero_t is None and y > 0.0 and y_next <= 0.0:
            frac = y / (y - y_next) if (y - y_next) != 0.0 else 0.0
            first_zero_t = t_curr + frac * step_h

        if clamp_min is not None and y_next < clamp_min:
            y_next = clamp_min
        if clamp_max is not None and y_next > clamp_max:
            y_next = clamp_max

        y = y_next
        t_vals.append(t_next)
        y_vals.append(y)

    return ODEResult(
        method="improved_euler",
        t=t_vals,
        y=y_vals,
        step_h=step_h,
        num_steps=n_steps,
        metadata={
            "order": 2,
            "requested_h": float(h),
            "function_evals": evals,
            "max_predictor_corrector_delta": max(predictor_corrections) if predictor_corrections else 0.0,
            "first_zero_crossing_t": first_zero_t,
        },
    )


def rk2(
    f: ODEFunction,
    t0: float,
    y0: float,
    t_end: float,
    h: float,
    clamp_min: Optional[float] = None,
    clamp_max: Optional[float] = None,
) -> ODEResult:
    """Solve y' = f(t, y) using 2nd-Order Runge-Kutta Method (Lab 12, O(h^2)).

    Formulas (matching GSL-321 Lab 12 manual):
        k1 = h * f(t_n, y_n)
        k2 = h * f(t_n + h, y_n + k1)
        y_{n+1} = y_n + 0.5 * (k1 + k2)
    """
    t0_f, y0_f, t_end_f, step_h, n_steps = _validate_ode_inputs(t0, y0, t_end, h)

    t_vals: List[float] = [t0_f]
    y_vals: List[float] = [y0_f]
    y = y0_f
    evals = 0
    first_zero_t: Optional[float] = None

    for i in range(n_steps):
        t_curr = t0_f + i * step_h
        t_next = t_end_f if i == n_steps - 1 else t0_f + (i + 1) * step_h

        k1 = step_h * float(f(t_curr, y))
        k2 = step_h * float(f(t_next, y + k1))
        evals += 2
        y_next = y + 0.5 * (k1 + k2)

        if first_zero_t is None and y > 0.0 and y_next <= 0.0:
            frac = y / (y - y_next) if (y - y_next) != 0.0 else 0.0
            first_zero_t = t_curr + frac * step_h

        if clamp_min is not None and y_next < clamp_min:
            y_next = clamp_min
        if clamp_max is not None and y_next > clamp_max:
            y_next = clamp_max

        y = y_next
        t_vals.append(t_next)
        y_vals.append(y)

    return ODEResult(
        method="rk2",
        t=t_vals,
        y=y_vals,
        step_h=step_h,
        num_steps=n_steps,
        metadata={
            "order": 2,
            "requested_h": float(h),
            "function_evals": evals,
            "first_zero_crossing_t": first_zero_t,
        },
    )


def rk3(
    f: ODEFunction,
    t0: float,
    y0: float,
    t_end: float,
    h: float,
    clamp_min: Optional[float] = None,
    clamp_max: Optional[float] = None,
) -> ODEResult:
    """Solve y' = f(t, y) using Classical 3rd-Order Runge-Kutta Method (Lab 12, O(h^3)).

    Formulas (matching GSL-321 Lab 12 manual):
        k1 = h * f(t_n, y_n)
        k2 = h * f(t_n + h/2, y_n + k1/2)
        k3 = h * f(t_n + h, y_n + 2*k2 - k1)
        y_{n+1} = y_n + (1/6) * (k1 + 4*k2 + k3)
    """
    t0_f, y0_f, t_end_f, step_h, n_steps = _validate_ode_inputs(t0, y0, t_end, h)

    t_vals: List[float] = [t0_f]
    y_vals: List[float] = [y0_f]
    y = y0_f
    evals = 0
    first_zero_t: Optional[float] = None

    for i in range(n_steps):
        t_curr = t0_f + i * step_h
        t_mid = t_curr + 0.5 * step_h
        t_next = t_end_f if i == n_steps - 1 else t0_f + (i + 1) * step_h

        k1 = step_h * float(f(t_curr, y))
        k2 = step_h * float(f(t_mid, y + 0.5 * k1))
        k3 = step_h * float(f(t_next, y + 2.0 * k2 - k1))
        evals += 3
        y_next = y + (1.0 / 6.0) * (k1 + 4.0 * k2 + k3)

        if first_zero_t is None and y > 0.0 and y_next <= 0.0:
            frac = y / (y - y_next) if (y - y_next) != 0.0 else 0.0
            first_zero_t = t_curr + frac * step_h

        if clamp_min is not None and y_next < clamp_min:
            y_next = clamp_min
        if clamp_max is not None and y_next > clamp_max:
            y_next = clamp_max

        y = y_next
        t_vals.append(t_next)
        y_vals.append(y)

    return ODEResult(
        method="rk3",
        t=t_vals,
        y=y_vals,
        step_h=step_h,
        num_steps=n_steps,
        metadata={
            "order": 3,
            "requested_h": float(h),
            "function_evals": evals,
            "first_zero_crossing_t": first_zero_t,
        },
    )


def rk4(
    f: ODEFunction,
    t0: float,
    y0: float,
    t_end: float,
    h: float,
    clamp_min: Optional[float] = None,
    clamp_max: Optional[float] = None,
) -> ODEResult:
    """Solve y' = f(t, y) using Classical 4th-Order Runge-Kutta Method (Lab 12, O(h^4)).

    Formulas (matching GSL-321 Lab 12 manual):
        k1 = h * f(t_n, y_n)
        k2 = h * f(t_n + h/2, y_n + k1/2)
        k3 = h * f(t_n + h/2, y_n + k2/2)
        k4 = h * f(t_n + h, y_n + k3)
        y_{n+1} = y_n + (1/6) * (k1 + 2*k2 + 2*k3 + k4)
    """
    t0_f, y0_f, t_end_f, step_h, n_steps = _validate_ode_inputs(t0, y0, t_end, h)

    t_vals: List[float] = [t0_f]
    y_vals: List[float] = [y0_f]
    y = y0_f
    evals = 0
    first_zero_t: Optional[float] = None

    for i in range(n_steps):
        t_curr = t0_f + i * step_h
        t_mid = t_curr + 0.5 * step_h
        t_next = t_end_f if i == n_steps - 1 else t0_f + (i + 1) * step_h

        k1 = step_h * float(f(t_curr, y))
        k2 = step_h * float(f(t_mid, y + 0.5 * k1))
        k3 = step_h * float(f(t_mid, y + 0.5 * k2))
        k4 = step_h * float(f(t_next, y + k3))
        evals += 4
        y_next = y + (1.0 / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

        if first_zero_t is None and y > 0.0 and y_next <= 0.0:
            frac = y / (y - y_next) if (y - y_next) != 0.0 else 0.0
            first_zero_t = t_curr + frac * step_h

        if clamp_min is not None and y_next < clamp_min:
            y_next = clamp_min
        if clamp_max is not None and y_next > clamp_max:
            y_next = clamp_max

        y = y_next
        t_vals.append(t_next)
        y_vals.append(y)

    return ODEResult(
        method="rk4",
        t=t_vals,
        y=y_vals,
        step_h=step_h,
        num_steps=n_steps,
        metadata={
            "order": 4,
            "requested_h": float(h),
            "function_evals": evals,
            "first_zero_crossing_t": first_zero_t,
        },
    )


ODE_SOLVERS: Dict[str, Callable[..., ODEResult]] = {
    "euler": euler,
    "improved_euler": improved_euler,
    "rk2": rk2,
    "rk3": rk3,
    "rk4": rk4,
}

ODE_SOLVER_LABELS: Dict[str, str] = {
    "euler": "Euler's Method (Lab 11, O(h))",
    "improved_euler": "Improved Euler / Heun (Lab 11, O(h^2))",
    "rk2": "Runge-Kutta 2nd Order (Lab 12, O(h^2))",
    "rk3": "Runge-Kutta 3rd Order (Lab 12, O(h^3))",
    "rk4": "Runge-Kutta 4th Order (Lab 12, O(h^4))",
}


def make_power_interpolator(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    repeat_cycle: bool = False,
) -> Callable[[float], float]:
    """Build a fast O(log N) piecewise-linear power sampler P_batt(t) in kW.

    Supports intermediate Runge-Kutta midpoint evaluations (t + h/2) cleanly and
    optional periodic repeating of the drive cycle for long-range depletion projection.
    """
    n = len(t_grid)
    if n < 2 or n != len(p_batt_kw):
        raise ValueError("t_grid and p_batt_kw must have matching lengths >= 2.")

    ts = [float(x) for x in t_grid]
    ps = [float(p) for p in p_batt_kw]
    t_start = ts[0]
    t_stop = ts[-1]
    period = t_stop - t_start
    if period <= 0.0:
        raise ValueError("t_grid must span a positive duration.")

    def sample_power_kw(t_val: float) -> float:
        tq = float(t_val)
        if repeat_cycle and period > 0.0:
            tq = t_start + ((tq - t_start) % period)
        else:
            if tq <= t_start:
                return ps[0]
            if tq >= t_stop:
                return ps[-1]

        idx = bisect.bisect_right(ts, tq) - 1
        idx = max(0, min(idx, n - 2))
        t_left, t_right = ts[idx], ts[idx + 1]
        dt = t_right - t_left
        if dt <= 0.0:
            return ps[idx]
        alpha = (tq - t_left) / dt
        return ps[idx] + alpha * (ps[idx + 1] - ps[idx])

    return sample_power_kw


def make_soc_ode_rhs(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    repeat_cycle: bool = False,
    soc_voltage_sag_coeff: float = 0.0,
) -> ODEFunction:
    """Create the Battery State-of-Charge ODE right-hand side d(SoC)/dt (SRS Section 3.3).

    Governing equation (SoC in %, t in seconds):
        d(SoC)/dt = -(P_batt(t) [kW] / (E_cap [kWh] * 3600)) * 100

    Optional ``soc_voltage_sag_coeff`` (> 0) models mild internal-resistance increase
    at lower SoC (making f(t, SoC) genuinely coupled to both t and SoC for ODE stability demos).
    """
    cap_kwh = float(battery_capacity_kwh)
    if cap_kwh <= 0.0:
        raise ValueError(f"battery_capacity_kwh must be > 0, got {cap_kwh}.")

    power_fn = make_power_interpolator(t_grid, p_batt_kw, repeat_cycle=repeat_cycle)
    scale = 100.0 / (cap_kwh * 3600.0)
    sag = float(soc_voltage_sag_coeff)

    def rhs(t_val: float, soc_pct: float) -> float:
        p_kw = power_fn(t_val)
        if sag > 0.0 and p_kw > 0.0:
            clamped_soc = max(0.0, min(100.0, float(soc_pct)))
            sag_factor = 1.0 + sag * ((100.0 - clamped_soc) / 100.0)
            p_kw *= sag_factor
        return -p_kw * scale

    return rhs


def build_battery_soc_ode(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
) -> ODEFunction:
    """Compatibility alias constructing ideal d(SoC)/dt (zero voltage sag)."""
    return make_soc_ode_rhs(
        t_grid=t_grid,
        p_batt_kw=p_batt_kw,
        battery_capacity_kwh=battery_capacity_kwh,
        repeat_cycle=False,
        soc_voltage_sag_coeff=0.0,
    )


def simulate_battery_soc(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 85.0,
    method: str = "rk4",
    step_h: float = 1.0,
    t_end: Optional[float] = None,
    repeat_cycle: bool = False,
    clamp_soc: bool = False,
    soc_voltage_sag_coeff: float = 0.0,
) -> ODEResult:
    """Simulate Battery SoC(t) over a drive cycle or projected horizon using a chosen ODE solver."""
    key = method.strip().lower()
    if key not in ODE_SOLVERS:
        raise ValueError(f"Unknown ODE method '{method}'. Choose from: {sorted(ODE_SOLVERS.keys())}")
    if not (0.0 <= initial_soc_pct <= 100.0):
        raise ValueError(f"initial_soc_pct must be in [0, 100], got {initial_soc_pct}.")

    t0 = float(t_grid[0])
    horizon = float(t_grid[-1]) if t_end is None else float(t_end)
    rhs = make_soc_ode_rhs(
        t_grid=t_grid,
        p_batt_kw=p_batt_kw,
        battery_capacity_kwh=battery_capacity_kwh,
        repeat_cycle=repeat_cycle,
        soc_voltage_sag_coeff=soc_voltage_sag_coeff,
    )
    clamp_min = 0.0 if clamp_soc else None
    clamp_max = 100.0 if clamp_soc else None
    res = ODE_SOLVERS[key](
        rhs,
        t0=t0,
        y0=float(initial_soc_pct),
        t_end=horizon,
        h=float(step_h),
        clamp_min=clamp_min,
        clamp_max=clamp_max,
    )
    res.metadata["initial_soc_pct"] = float(initial_soc_pct)
    res.metadata["final_soc_pct"] = res.y[-1]
    res.metadata["soc_drop_pct"] = float(initial_soc_pct) - res.y[-1]
    res.metadata["repeat_cycle"] = repeat_cycle
    return res


def benchmark_ode_solvers(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 85.0,
    step_h: float = 5.0,
    t_end: Optional[float] = None,
    repeat_cycle: bool = False,
    soc_voltage_sag_coeff: float = 0.05,
    reference_h: Optional[float] = None,
) -> Dict[str, Any]:
    """Run all 5 ODE solvers (Euler, Improved Euler, RK2, RK3, RK4) and benchmark vs fine-step RK4.

    Implements SRS FR-08.3 and Ticket #29.
    """
    t0 = float(t_grid[0])
    horizon = float(t_grid[-1]) if t_end is None else float(t_end)
    ref_h = float(reference_h) if reference_h is not None else min(0.5, float(step_h) / 4.0)

    rhs = make_soc_ode_rhs(
        t_grid=t_grid,
        p_batt_kw=p_batt_kw,
        battery_capacity_kwh=battery_capacity_kwh,
        repeat_cycle=repeat_cycle,
        soc_voltage_sag_coeff=soc_voltage_sag_coeff,
    )

    ref_result = rk4(rhs, t0=t0, y0=float(initial_soc_pct), t_end=horizon, h=ref_h)
    ref_interp = make_power_interpolator(ref_result.t, ref_result.y, repeat_cycle=False)
    ref_final = ref_result.y[-1]

    results: Dict[str, ODEResult] = {}
    summary_rows: List[Dict[str, Any]] = []

    for key in ("euler", "improved_euler", "rk2", "rk3", "rk4"):
        t_start_perf = time.perf_counter()
        res = ODE_SOLVERS[key](rhs, t0=t0, y0=float(initial_soc_pct), t_end=horizon, h=float(step_h))
        elapsed_ms = (time.perf_counter() - t_start_perf) * 1000.0

        pointwise_errors = [abs(yv - ref_interp(tv)) for tv, yv in zip(res.t, res.y)]
        max_abs_err = max(pointwise_errors) if pointwise_errors else 0.0
        final_abs_err = abs(res.y[-1] - ref_final)
        final_rel_err_pct = (final_abs_err / abs(ref_final) * 100.0) if abs(ref_final) > 1e-12 else 0.0

        res.metadata["elapsed_ms"] = elapsed_ms
        res.metadata["max_abs_error_pct_pts"] = max_abs_err
        res.metadata["final_abs_error_pct_pts"] = final_abs_err
        results[key] = res

        summary_rows.append(
            {
                "method": key,
                "method_key": key,
                "label": ODE_SOLVER_LABELS[key],
                "order": res.metadata["order"],
                "step_h": res.step_h,
                "step_h_sec": res.step_h,
                "num_steps": res.num_steps,
                "function_evals": res.metadata["function_evals"],
                "final_soc_pct": res.y[-1],
                "soc_drop_pct": float(initial_soc_pct) - res.y[-1],
                "final_abs_error": final_abs_err,
                "end_abs_error_pct": final_abs_err,
                "max_abs_error": max_abs_err,
                "max_abs_error_pct": max_abs_err,
                "final_rel_error_pct": final_rel_err_pct,
                "elapsed_ms": elapsed_ms,
            }
        )

    return {
        "step_h": float(step_h),
        "reference_h": ref_h,
        "reference": ref_result,
        "results": results,
        "summary_rows": summary_rows,
    }


def benchmark_soc_ode_solvers(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 100.0,
    step_h: float = 5.0,
    soc_voltage_sag_coeff: float = 0.0,
) -> Dict[str, Any]:
    """Compatibility wrapper over ``benchmark_ode_solvers`` returning unified schema."""
    bench = benchmark_ode_solvers(
        t_grid=t_grid,
        p_batt_kw=p_batt_kw,
        battery_capacity_kwh=battery_capacity_kwh,
        initial_soc_pct=initial_soc_pct,
        step_h=step_h,
        soc_voltage_sag_coeff=soc_voltage_sag_coeff,
    )
    # Expose concise display method string under `method` while keeping `method_key` & `label`
    formatted_rows = [
        {**r, "method": r["label"], "method_key": r["method_key"]}
        for r in bench["summary_rows"]
    ]
    return {
        **bench,
        "summary_rows": formatted_rows,
    }


def step_size_truncation_study(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 85.0,
    step_sizes: Sequence[float] = (1.0, 2.0, 5.0, 10.0, 20.0),
    soc_voltage_sag_coeff: float = 0.05,
) -> List[Dict[str, Any]]:
    """Evaluate how global truncation error grows with step size h across all 5 ODE solvers."""
    t0 = float(t_grid[0])
    t_end = float(t_grid[-1])
    duration = t_end - t0
    valid_steps = [float(s) for s in step_sizes if 0.0 < float(s) <= duration]
    if not valid_steps:
        valid_steps = [max(0.5, duration / 10.0)]

    ref_h = min(0.25, min(valid_steps) / 4.0)
    rhs = make_soc_ode_rhs(
        t_grid=t_grid,
        p_batt_kw=p_batt_kw,
        battery_capacity_kwh=battery_capacity_kwh,
        repeat_cycle=False,
        soc_voltage_sag_coeff=soc_voltage_sag_coeff,
    )
    ref_final = rk4(rhs, t0=t0, y0=float(initial_soc_pct), t_end=t_end, h=ref_h).y[-1]

    rows: List[Dict[str, Any]] = []
    for h_val in valid_steps:
        row: Dict[str, Any] = {"step_h_sec": h_val}
        for key in ("euler", "improved_euler", "rk2", "rk3", "rk4"):
            res = ODE_SOLVERS[key](rhs, t0=t0, y0=float(initial_soc_pct), t_end=t_end, h=h_val)
            row[f"{key}_final_soc"] = res.y[-1]
            row[f"{key}_abs_error"] = abs(res.y[-1] - ref_final)
        rows.append(row)
    return rows


def estimate_depletion_horizon_sec(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 85.0,
) -> Optional[float]:
    """Estimate total driving seconds required to drain battery from initial_soc_pct to 0%.

    Uses average power draw over the cycle to establish a generous upper time bound
    for repeating-cycle ODE projection and Labs 4-5 root bracketing.
    """
    if len(t_grid) < 2 or len(t_grid) != len(p_batt_kw):
        return None
    duration = float(t_grid[-1]) - float(t_grid[0])
    if duration <= 0.0:
        return None

    energy_kws = 0.0
    for i in range(len(t_grid) - 1):
        dt = float(t_grid[i + 1]) - float(t_grid[i])
        energy_kws += 0.5 * dt * (float(p_batt_kw[i]) + float(p_batt_kw[i + 1]))
    avg_p_kw = energy_kws / duration
    if avg_p_kw <= 1e-6:
        return None

    usable_kwh = float(battery_capacity_kwh) * (float(initial_soc_pct) / 100.0)
    return (usable_kwh / avg_p_kw) * 3600.0
