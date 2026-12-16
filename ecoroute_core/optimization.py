"""From-scratch Golden Section Search optimization (GSL-321 Lab 13).

Implements SRS Section 3.3, Section 6.2, FR-10, and NFR-02:
- ``golden_section_min(f, a, b, tol=1e-5, max_iter=200)``
- ``golden_section_max(f, a, b, tol=1e-5, max_iter=200)``
- Full iteration history ``(k, a, b, x1, x2, f1, f2, width)`` showing golden-ratio
  interval shrinkage by factor ``1 / phi ~= 0.618034`` per iteration.
- EV steady-state optimal eco-cruising speed finder & sensitivity sweep across
  AC power load, payload mass, and headwind.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence

from ecoroute_core.types import OptimizationResult

GOLDEN_RATIO = (1.0 + math.sqrt(5.0)) / 2.0  # phi ~= 1.618033988749895
INV_PHI = GOLDEN_RATIO - 1.0  # 1 / phi ~= 0.6180339887498949


def _golden_section_core(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float,
    max_iter: int,
    maximize: bool,
) -> OptimizationResult:
    a_f, b_f, tol_f = float(a), float(b), float(tol)
    max_i = int(max_iter)
    if not (math.isfinite(a_f) and math.isfinite(b_f)) or b_f <= a_f:
        raise ValueError(f"Optimization interval must have finite a < b, got [{a}, {b}].")
    if not math.isfinite(tol_f) or tol_f <= 0.0:
        raise ValueError(f"Tolerance tol must be finite and > 0, got {tol}.")
    if max_i < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}.")

    lo, hi = a_f, b_f
    x1 = hi - INV_PHI * (hi - lo)
    x2 = lo + INV_PHI * (hi - lo)
    f1 = float(f(x1))
    f2 = float(f(x2))
    if not (math.isfinite(f1) and math.isfinite(f2)):
        raise ValueError("Objective function returned non-finite values inside [a, b].")

    history: List[Dict[str, float]] = []
    converged = False
    iters = 0

    for k in range(1, max_i + 1):
        iters = k
        width = hi - lo
        history.append(
            {
                "k": float(k),
                "a": lo,
                "b": hi,
                "x1": x1,
                "x2": x2,
                "f1": f1,
                "f2": f2,
                "width": width,
            }
        )
        if width <= tol_f:
            converged = True
            break

        choose_left = (f1 > f2) if maximize else (f1 < f2)
        if choose_left:
            hi = x2
            x2, f2 = x1, f1
            x1 = hi - INV_PHI * (hi - lo)
            f1 = float(f(x1))
        else:
            lo = x1
            x1, f1 = x2, f2
            x2 = lo + INV_PHI * (hi - lo)
            f2 = float(f(x2))

    x_opt = 0.5 * (lo + hi)
    f_opt = float(f(x_opt))
    if (hi - lo) <= tol_f:
        converged = True

    return OptimizationResult(
        method="golden_section_max" if maximize else "golden_section_min",
        x_opt=x_opt,
        f_opt=f_opt,
        iterations=iters,
        converged=converged,
        history=history,
        metadata={"final_width": hi - lo, "initial_interval": (a_f, b_f)},
    )


def golden_section_min(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-5,
    max_iter: int = 200,
) -> OptimizationResult:
    """Find the minimum of unimodal f(x) on [a, b] via Golden Section Search (Lab 13)."""
    return _golden_section_core(f, a, b, tol=tol, max_iter=max_iter, maximize=False)


def golden_section_max(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-5,
    max_iter: int = 200,
) -> OptimizationResult:
    """Find the maximum of unimodal f(x) on [a, b] via Golden Section Search (Lab 13)."""
    return _golden_section_core(f, a, b, tol=tol, max_iter=max_iter, maximize=True)


def optimize_eco_cruising_speed(
    wh_per_km_fn: Callable[[float], float],
    range_km_fn: Callable[[float], float],
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    tol: float = 1e-5,
) -> Dict[str, Any]:
    """Minimize Wh/km and maximize Range(v) over [v_min_kmh, v_max_kmh] via Golden Section."""
    min_wh = golden_section_min(wh_per_km_fn, v_min_kmh, v_max_kmh, tol=tol)
    max_rng = golden_section_max(range_km_fn, v_min_kmh, v_max_kmh, tol=tol)
    return {
        "min_wh_result": min_wh,
        "max_range_result": max_rng,
        "optimal_speed_kmh": min_wh.x_opt,
        "min_wh_per_km": min_wh.f_opt,
        "max_range_km": max_rng.f_opt,
        "speed_agreement_kmh": abs(min_wh.x_opt - max_rng.x_opt),
    }


def sensitivity_sweep_eco_speed(
    evaluator: Callable[[float, float], float],
    param_values: Sequence[float],
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    tol: float = 1e-4,
    battery_capacity_kwh: float = 60.0,
) -> List[Dict[str, float]]:
    """Run Golden Section Search across a parameter sweep (AC load, mass, or headwind)."""
    rows: List[Dict[str, float]] = []
    for pval in param_values:
        p = float(pval)
        res = golden_section_min(lambda v, pv=p: evaluator(v, pv), v_min_kmh, v_max_kmh, tol=tol)
        max_range = (battery_capacity_kwh * 1000.0) / res.f_opt if res.f_opt > 0.0 else math.inf
        rows.append(
            {
                "param_value": p,
                "optimal_speed_kmh": res.x_opt,
                "min_wh_per_km": res.f_opt,
                "max_range_km": max_range,
                "iterations": float(res.iterations),
            }
        )
    return rows
