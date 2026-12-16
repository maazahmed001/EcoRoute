"""From-scratch ODE solvers for EV Battery State-of-Charge (GSL-321 Labs 11 & 12).

Implements SRS Section 2.4, Section 3.3, Section 6.2, FR-08, and NFR-04:
- Integer step-count loop guard N = round((t_end - t0) / h) eliminating float overshoot.
- Lab 11: Euler's Method & Improved Euler (Predictor-Corrector / Heun).
- Lab 12: Runge-Kutta 2nd Order (Midpoint / Heun RK2), RK3 (Kutta's 3rd Order), and
  Classic RK4.
- Continuous battery SoC ODE constructor d(SoC)/dt = -P_batt(t) / (E_cap * 3600) * 100
  and 5-solver global truncation error benchmarker vs fine-step RK4 reference.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Sequence, Tuple

from ecoroute_core.types import ODEResult


def _prepare_ode_grid(t0: float, y0: float, t_end: float, h: float) -> Tuple[float, float, float, float, int]:
    t0_f, y0_f, t_end_f, h_f = float(t0), float(y0), float(t_end), float(h)
    for name, val in [("t0", t0_f), ("y0", y0_f), ("t_end", t_end_f), ("h", h_f)]:
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite, got {val}.")
    if h_f <= 0.0:
        raise ValueError(f"Step size h must be > 0, got {h_f}.")
    if t_end_f <= t0_f:
        raise ValueError(f"t_end ({t_end_f}) must be greater than t0 ({t0_f}).")
    span = t_end_f - t0_f
    n_steps = max(1, int(round(span / h_f)))
    eff_h = span / n_steps
    return t0_f, y0_f, t_end_f, eff_h, n_steps


def euler(
    f: Callable[[float, float], float],
    t0: float,
    y0: float,
    t_end: float,
    h: float,
) -> ODEResult:
    """Solve y' = f(t, y) via Euler's Method (Lab 11, O(h)) with exact integer step count."""
    t0_f, y0_f, _, eff_h, n_steps = _prepare_ode_grid(t0, y0, t_end, h)
    ts = [t0_f]
    ys = [y0_f]
    y = y0_f
    for k in range(n_steps):
        tk = t0_f + k * eff_h
        slope = float(f(tk, y))
        y = y + eff_h * slope
        ts.append(t0_f + (k + 1) * eff_h)
        ys.append(y)
    return ODEResult(method="euler", t=ts, y=ys, step_h=eff_h, num_steps=n_steps, metadata={"order": 1})


def improved_euler(
    f: Callable[[float, float], float],
    t0: float,
    y0: float,
    t_end: float,
    h: float,
) -> ODEResult:
    """Solve y' = f(t, y) via Improved Euler / Heun Predictor-Corrector (Lab 11, O(h^2))."""
    t0_f, y0_f, _, eff_h, n_steps = _prepare_ode_grid(t0, y0, t_end, h)
    ts = [t0_f]
    ys = [y0_f]
    y = y0_f
    for k in range(n_steps):
        tk = t0_f + k * eff_h
        t_next = t0_f + (k + 1) * eff_h
        k1 = float(f(tk, y))
        y_pred = y + eff_h * k1
        k2 = float(f(t_next, y_pred))
        y = y + 0.5 * eff_h * (k1 + k2)
        ts.append(t_next)
        ys.append(y)
    return ODEResult(method="improved_euler", t=ts, y=ys, step_h=eff_h, num_steps=n_steps, metadata={"order": 2})


def rk2(
    f: Callable[[float, float], float],
    t0: float,
    y0: float,
    t_end: float,
    h: float,
) -> ODEResult:
    """Solve y' = f(t, y) via 2nd-Order Runge-Kutta Midpoint Method (Lab 12, O(h^2))."""
    t0_f, y0_f, _, eff_h, n_steps = _prepare_ode_grid(t0, y0, t_end, h)
    ts = [t0_f]
    ys = [y0_f]
    y = y0_f
    for k in range(n_steps):
        tk = t0_f + k * eff_h
        k1 = eff_h * float(f(tk, y))
        k2 = eff_h * float(f(tk + 0.5 * eff_h, y + 0.5 * k1))
        y = y + k2
        ts.append(t0_f + (k + 1) * eff_h)
        ys.append(y)
    return ODEResult(method="rk2", t=ts, y=ys, step_h=eff_h, num_steps=n_steps, metadata={"order": 2})


def rk3(
    f: Callable[[float, float], float],
    t0: float,
    y0: float,
    t_end: float,
    h: float,
) -> ODEResult:
    """Solve y' = f(t, y) via Kutta's Classic 3rd-Order Runge-Kutta (Lab 12, O(h^3))."""
    t0_f, y0_f, _, eff_h, n_steps = _prepare_ode_grid(t0, y0, t_end, h)
    ts = [t0_f]
    ys = [y0_f]
    y = y0_f
    for k in range(n_steps):
        tk = t0_f + k * eff_h
        k1 = eff_h * float(f(tk, y))
        k2 = eff_h * float(f(tk + 0.5 * eff_h, y + 0.5 * k1))
        k3 = eff_h * float(f(tk + eff_h, y - k1 + 2.0 * k2))
        y = y + (k1 + 4.0 * k2 + k3) / 6.0
        ts.append(t0_f + (k + 1) * eff_h)
        ys.append(y)
    return ODEResult(method="rk3", t=ts, y=ys, step_h=eff_h, num_steps=n_steps, metadata={"order": 3})


def rk4(
    f: Callable[[float, float], float],
    t0: float,
    y0: float,
    t_end: float,
    h: float,
) -> ODEResult:
    """Solve y' = f(t, y) via Classic 4th-Order Runge-Kutta (Lab 12, O(h^4))."""
    t0_f, y0_f, _, eff_h, n_steps = _prepare_ode_grid(t0, y0, t_end, h)
    ts = [t0_f]
    ys = [y0_f]
    y = y0_f
    for k in range(n_steps):
        tk = t0_f + k * eff_h
        k1 = eff_h * float(f(tk, y))
        k2 = eff_h * float(f(tk + 0.5 * eff_h, y + 0.5 * k1))
        k3 = eff_h * float(f(tk + 0.5 * eff_h, y + 0.5 * k2))
        k4 = eff_h * float(f(tk + eff_h, y + k3))
        y = y + (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0
        ts.append(t0_f + (k + 1) * eff_h)
        ys.append(y)
    return ODEResult(method="rk4", t=ts, y=ys, step_h=eff_h, num_steps=n_steps, metadata={"order": 4})


def build_battery_soc_ode(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
) -> Callable[[float, float], float]:
    """Construct continuous d(SoC)/dt callable from discrete battery electrical power P(t) [kW].

    SRS Section 3.3:
        d(SoC)/dt = -(P_batt_kW(t) / (E_cap_kWh * 3600)) * 100   [%/s]
    """
    ts = [float(ti) for ti in t_grid]
    ps = [float(pi) for pi in p_batt_kw]
    if len(ts) != len(ps) or len(ts) < 2:
        raise ValueError("t_grid and p_batt_kw must have identical lengths >= 2.")
    cap = float(battery_capacity_kwh)
    if cap <= 0.0:
        raise ValueError(f"battery_capacity_kwh must be > 0, got {cap}.")
    scale = -100.0 / (cap * 3600.0)
    t_first, t_last = ts[0], ts[-1]

    def _interp_power(t_q: float) -> float:
        if t_q <= t_first:
            return ps[0]
        if t_q >= t_last:
            return ps[-1]
        lo, hi = 0, len(ts) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if ts[mid + 1] < t_q:
                lo = mid + 1
            else:
                hi = mid
        frac = (t_q - ts[lo]) / (ts[lo + 1] - ts[lo])
        return ps[lo] + frac * (ps[lo + 1] - ps[lo])

    def dsoc_dt(t_q: float, _soc: float) -> float:
        return scale * _interp_power(float(t_q))

    return dsoc_dt


def benchmark_soc_ode_solvers(
    t_grid: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 100.0,
    step_h: float = 5.0,
) -> Dict[str, Any]:
    """Run all 5 ODE solvers (Euler -> RK4) at step_h and measure error vs fine RK4 reference."""
    f_soc = build_battery_soc_ode(t_grid, p_batt_kw, battery_capacity_kwh)
    t0, t_end = float(t_grid[0]), float(t_grid[-1])
    ref_h = min(0.5, float(step_h) / 4.0)
    ref = rk4(f_soc, t0, initial_soc_pct, t_end, ref_h)

    solvers = {
        "euler": ("Euler (Lab 11, O(h))", euler),
        "improved_euler": ("Improved Euler / Heun (Lab 11, O(h²))", improved_euler),
        "rk2": ("RK2 Midpoint (Lab 12, O(h²))", rk2),
        "rk3": ("RK3 Kutta (Lab 12, O(h³))", rk3),
        "rk4": ("RK4 Classic (Lab 12, O(h⁴))", rk4),
    }

    results: Dict[str, ODEResult] = {}
    summary: List[Dict[str, Any]] = []

    def _ref_at(tq: float) -> float:
        rts, rys = ref.t, ref.y
        if tq <= rts[0]:
            return rys[0]
        if tq >= rts[-1]:
            return rys[-1]
        lo, hi = 0, len(rts) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if rts[mid + 1] < tq:
                lo = mid + 1
            else:
                hi = mid
        frac = (tq - rts[lo]) / (rts[lo + 1] - rts[lo])
        return rys[lo] + frac * (rys[lo + 1] - rys[lo])

    for key, (label, fn) in solvers.items():
        res = fn(f_soc, t0, initial_soc_pct, t_end, step_h)
        results[key] = res
        errs = [abs(yi - _ref_at(ti)) for ti, yi in zip(res.t, res.y)]
        summary.append(
            {
                "method_key": key,
                "method": label,
                "step_h": res.step_h,
                "num_steps": res.num_steps,
                "final_soc_pct": res.y[-1],
                "soc_drop_pct": initial_soc_pct - res.y[-1],
                "end_abs_error_pct": abs(res.y[-1] - ref.y[-1]),
                "max_abs_error_pct": max(errs),
            }
        )

    return {
        "reference": ref,
        "results": results,
        "summary_rows": summary,
    }
