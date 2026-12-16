"""Calculus theorem verifiers: EVT, IVT & MVT (GSL-321 Lab 3).

Implements SRS FR-12.3, FR-09, FR-10, and Issue #39:
- Extreme Value Theorem (EVT): symbolic critical points via SymPy f'(x) = 0 plus
  interval endpoints [a, b], AND discrete EV trip peak power/speed extrema.
- Intermediate Value Theorem (IVT): sign-change root existence check for f(x) = target
  (e.g., SoC(t) = 0% and SoC(t) = 15% reserve thresholds).
- Mean Value Theorem (MVT): symbolic/numerical solution of f'(c) = (f(b)-f(a))/(b-a)
  for c in (a, b), AND discrete EV trip timestamp where instantaneous acceleration
  matches average trip acceleration.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import sympy as sp

from ecoroute_core.types import EVTResult, IVTResult, MVTResult


def _parse_sympy_expr(expr: Union[str, sp.Expr], var: str = "x") -> Tuple[sp.Symbol, sp.Expr]:
    sym = sp.Symbol(var, real=True)
    if isinstance(expr, sp.Expr):
        # Substitute matching symbol name to ensure real-assumption consistency
        matching = [s for s in expr.free_symbols if s.name == var]
        parsed = expr.subs(matching[0], sym) if matching else expr
    elif isinstance(expr, str):
        try:
            parsed = sp.sympify(expr, locals={var: sym})
        except Exception as exc:
            raise ValueError(f"Could not parse symbolic expression '{expr}': {exc}") from exc
    else:
        raise TypeError(f"expr must be a SymPy Expr or str, got {type(expr).__name__}.")

    extra = [s for s in parsed.free_symbols if s.name != var]
    if extra:
        raise ValueError(
            f"Expression contains unexpected free symbol(s) {[str(s) for s in extra]}; "
            f"expected only '{var}'."
        )
    return sym, parsed


def _validate_interval(a: float, b: float) -> Tuple[float, float]:
    a_f, b_f = float(a), float(b)
    if not (math.isfinite(a_f) and math.isfinite(b_f)):
        raise ValueError(f"Interval bounds must be finite, got [{a}, {b}].")
    if b_f <= a_f:
        raise ValueError(f"Interval requires a < b, got [{a_f}, {b_f}].")
    return a_f, b_f


def _extract_real_roots_in_open_interval(
    equation: sp.Expr,
    sym: sp.Symbol,
    a: float,
    b: float,
    tol: float = 1e-9,
) -> List[float]:
    """Find real solutions of equation == 0 strictly inside (a, b).

    Attempts exact symbolic ``sp.solve`` first, falling back to bracketed bisection
    across a dense sub-grid for transcendental equations where closed-form solve fails.
    """
    roots: List[float] = []
    try:
        sols = sp.solve(sp.Eq(equation, 0), sym)
    except Exception:
        sols = []

    for sol in sols:
        try:
            c_val = complex(sol.evalf())
        except Exception:
            continue
        if abs(c_val.imag) <= 1e-7:
            r = float(c_val.real)
            if a + tol < r < b - tol and math.isfinite(r):
                roots.append(r)

    if not roots:
        # Numeric sign-change scan + pure bisection fallback for transcendental f'(x)
        f_num = sp.lambdify(sym, equation, "math")
        n_scan = 400
        step = (b - a) / n_scan
        prev_x = a + 1e-9 * (b - a)
        try:
            prev_y = float(f_num(prev_x))
        except Exception:
            prev_y = math.nan

        for i in range(1, n_scan):
            curr_x = a + i * step
            try:
                curr_y = float(f_num(curr_x))
            except Exception:
                prev_x, prev_y = curr_x, math.nan
                continue

            if math.isfinite(curr_y) and abs(curr_y) < 1e-11:
                roots.append(curr_x)
            elif math.isfinite(prev_y) and math.isfinite(curr_y) and prev_y * curr_y < 0.0:
                lo, hi = prev_x, curr_x
                flo = prev_y
                for _ in range(80):
                    mid = 0.5 * (lo + hi)
                    fmid = float(f_num(mid))
                    if abs(fmid) < 1e-12 or (hi - lo) < 1e-12:
                        lo = hi = mid
                        break
                    if flo * fmid < 0.0:
                        hi = mid
                    else:
                        lo = mid
                        flo = fmid
                roots.append(0.5 * (lo + hi))
            prev_x, prev_y = curr_x, curr_y

    # Deduplicate roots within 1e-6
    roots.sort()
    unique: List[float] = []
    for r in roots:
        if not unique or abs(r - unique[-1]) > 1e-6:
            unique.append(r)
    return unique


# ======================================================================
# 1. Extreme Value Theorem (EVT) — Symbolic & Discrete Trip Extrema
# ======================================================================


def extreme_value_theorem(
    expr: Union[str, sp.Expr],
    a: float,
    b: float,
    var: str = "x",
    num_samples: int = 200,
) -> EVTResult:
    """Verify the Extreme Value Theorem on [a, b] via critical points f'(x) = 0 + endpoints.

    Reproduces Lab 3 EVT tasks and cross-verifies Lab 13 Wh/km optimal cruising speed.
    """
    a_f, b_f = _validate_interval(a, b)
    sym, parsed = _parse_sympy_expr(expr, var=var)
    deriv = sp.diff(parsed, sym)

    f_num = sp.lambdify(sym, parsed, "math")
    f_a = float(f_num(a_f))
    f_b = float(f_num(b_f))
    if not (math.isfinite(f_a) and math.isfinite(f_b)):
        raise ValueError(f"Function is not finite at endpoints [{a_f}, {b_f}].")

    crit_xs = _extract_real_roots_in_open_interval(deriv, sym, a_f, b_f)
    crit_points: List[Tuple[float, float]] = []
    for cx in crit_xs:
        cy = float(f_num(cx))
        if math.isfinite(cy):
            crit_points.append((cx, cy))

    candidates: List[Tuple[float, float]] = [(a_f, f_a), (b_f, f_b)] + crit_points
    min_x, min_val = min(candidates, key=lambda pair: pair[1])
    max_x, max_val = max(candidates, key=lambda pair: pair[1])

    n_pts = max(20, int(num_samples))
    xs = [a_f + (b_f - a_f) * i / (n_pts - 1) for i in range(n_pts)]
    ys = [float(f_num(xi)) for xi in xs]

    return EVTResult(
        interval=(a_f, b_f),
        min_x=min_x,
        min_value=min_val,
        max_x=max_x,
        max_value=max_val,
        critical_points=crit_points,
        endpoint_values=(f_a, f_b),
        sample_x=xs,
        sample_y=ys,
        expression_str=str(parsed),
        derivative_str=str(deriv),
        metadata={"candidate_count": len(candidates)},
    )


def discrete_trip_evt(
    t: Sequence[float],
    values: Sequence[float],
    label: str = "Battery Power (kW)",
) -> Dict[str, Any]:
    """Compute discrete Extreme Value Theorem global min/max on an EV telemetry series."""
    t_list = [float(v) for v in t]
    y_list = [float(v) for v in values]
    if len(t_list) != len(y_list):
        raise ValueError(f"t and values must have identical length ({len(t_list)} vs {len(y_list)}).")
    if len(t_list) < 2:
        raise ValueError("Discrete EVT requires at least 2 telemetry samples.")
    for idx, (ti, yi) in enumerate(zip(t_list, y_list)):
        if not (math.isfinite(ti) and math.isfinite(yi)):
            raise ValueError(f"Non-finite value at index {idx}: ({ti}, {yi}).")

    min_idx = min(range(len(y_list)), key=lambda i: y_list[i])
    max_idx = max(range(len(y_list)), key=lambda i: y_list[i])

    return {
        "label": label,
        "interval": (t_list[0], t_list[-1]),
        "min_index": min_idx,
        "min_time_sec": t_list[min_idx],
        "min_value": y_list[min_idx],
        "max_index": max_idx,
        "max_time_sec": t_list[max_idx],
        "max_value": y_list[max_idx],
        "span": y_list[max_idx] - y_list[min_idx],
    }


# ======================================================================
# 2. Intermediate Value Theorem (IVT) — Root Existence Guarantee
# ======================================================================


def intermediate_value_theorem(
    f: Callable[[float], float],
    a: float,
    b: float,
    target: float = 0.0,
    endpoint_tol: float = 1e-12,
) -> IVTResult:
    """Verify the Intermediate Value Theorem for ``f(x) = target`` on ``[a, b]``.

    Evaluates ``g(x) = f(x) - target`` at endpoints ``a`` and ``b``:
    - If ``|g(a)| <= endpoint_tol`` or ``|g(b)| <= endpoint_tol``: exact endpoint root.
    - If ``g(a) * g(b) < 0``: strict sign change guarantees at least one root in ``(a, b)``.
    - Otherwise: IVT precondition is NOT satisfied on ``[a, b]``.
    """
    a_f, b_f = _validate_interval(a, b)
    target_f = float(target)
    if not math.isfinite(target_f):
        raise ValueError(f"target must be finite, got {target}.")

    fa = float(f(a_f))
    fb = float(f(b_f))
    if not (math.isfinite(fa) and math.isfinite(fb)):
        raise ValueError(f"f(x) returned non-finite value at interval endpoints: f({a_f})={fa}, f({b_f})={fb}.")

    ga = fa - target_f
    gb = fb - target_f

    if abs(ga) <= endpoint_tol:
        return IVTResult(
            interval=(a_f, b_f),
            target=target_f,
            f_a=fa,
            f_b=fb,
            g_a=ga,
            g_b=gb,
            root_guaranteed=True,
            exact_endpoint_root=a_f,
            message=f"Exact root found at left endpoint x = {a_f:.6g} where f(a) = {fa:.6g}.",
        )
    if abs(gb) <= endpoint_tol:
        return IVTResult(
            interval=(a_f, b_f),
            target=target_f,
            f_a=fa,
            f_b=fb,
            g_a=ga,
            g_b=gb,
            root_guaranteed=True,
            exact_endpoint_root=b_f,
            message=f"Exact root found at right endpoint x = {b_f:.6g} where f(b) = {fb:.6g}.",
        )

    if ga * gb < 0.0:
        return IVTResult(
            interval=(a_f, b_f),
            target=target_f,
            f_a=fa,
            f_b=fb,
            g_a=ga,
            g_b=gb,
            root_guaranteed=True,
            exact_endpoint_root=None,
            message=(
                f"IVT verified: g({a_f:.4g}) = {ga:.4g} and g({b_f:.4g}) = {gb:.4g} "
                f"have opposite signs (product {ga * gb:.4g} < 0), guaranteeing a root in ({a_f:.4g}, {b_f:.4g})."
            ),
        )

    return IVTResult(
        interval=(a_f, b_f),
        target=target_f,
        f_a=fa,
        f_b=fb,
        g_a=ga,
        g_b=gb,
        root_guaranteed=False,
        exact_endpoint_root=None,
        message=(
            f"IVT not satisfied on [{a_f:.4g}, {b_f:.4g}]: g(a) = {ga:.4g} and g(b) = {gb:.4g} "
            "share the same sign; bracketing root-finders cannot guarantee a root here."
        ),
    )


# ======================================================================
# 3. Mean Value Theorem (MVT) — Symbolic & Discrete EV Trip Acceleration
# ======================================================================


def mean_value_theorem(
    expr: Union[str, sp.Expr],
    a: float,
    b: float,
    var: str = "x",
    num_samples: int = 200,
) -> MVTResult:
    """Verify Mean Value Theorem on [a, b]: find all c in (a, b) with f'(c) = (f(b)-f(a))/(b-a)."""
    a_f, b_f = _validate_interval(a, b)
    sym, parsed = _parse_sympy_expr(expr, var=var)
    deriv = sp.diff(parsed, sym)

    f_num = sp.lambdify(sym, parsed, "math")
    fa = float(f_num(a_f))
    fb = float(f_num(b_f))
    if not (math.isfinite(fa) and math.isfinite(fb)):
        raise ValueError(f"Function is not finite at endpoints [{a_f}, {b_f}].")

    secant_slope = (fb - fa) / (b_f - a_f)
    mvt_eq = deriv - sp.Float(secant_slope)
    c_points = _extract_real_roots_in_open_interval(mvt_eq, sym, a_f, b_f)
    c_values = [float(f_num(c)) for c in c_points]

    # Constant / linear special case where f'(x) == secant_slope identically on (a, b)
    if not c_points and sp.simplify(deriv - secant_slope) == 0:
        mid = 0.5 * (a_f + b_f)
        c_points = [mid]
        c_values = [float(f_num(mid))]
        msg = (
            f"f(x) is linear on [{a_f:.4g}, {b_f:.4g}]; every c in ({a_f:.4g}, {b_f:.4g}) "
            f"satisfies f'(c) = {secant_slope:.6g} (showing midpoint c = {mid:.6g})."
        )
    elif c_points:
        c_str = ", ".join(f"{c:.6g}" for c in c_points)
        msg = (
            f"MVT verified: secant slope = {secant_slope:.6g}, matched by tangent f'(c) "
            f"at c = {c_str} in ({a_f:.4g}, {b_f:.4g})."
        )
    else:
        msg = (
            f"No interior point c in ({a_f:.4g}, {b_f:.4g}) found where f'(c) = {secant_slope:.6g} "
            "(check differentiability on (a, b))."
        )

    n_pts = max(20, int(num_samples))
    xs = [a_f + (b_f - a_f) * i / (n_pts - 1) for i in range(n_pts)]
    ys = [float(f_num(xi)) for xi in xs]

    return MVTResult(
        interval=(a_f, b_f),
        f_a=fa,
        f_b=fb,
        secant_slope=secant_slope,
        c_points=c_points,
        c_values=c_values,
        sample_x=xs,
        sample_y=ys,
        expression_str=str(parsed),
        derivative_str=str(deriv),
        message=msg,
    )


def discrete_trip_mvt(
    t: Sequence[float],
    speed_kmh: Sequence[float],
    accel_ms2: Sequence[float],
) -> Dict[str, Any]:
    """Apply Mean Value Theorem to an EV drive cycle: find c where a(c) == a_avg.

    Computes average trip acceleration ``a_avg = (v(t_end) - v(t_0)) / (t_end - t_0)``
    in m/s^2 and finds all timestamps ``c`` where the instantaneous acceleration
    series ``a(t)`` crosses or matches ``a_avg`` (with linear interpolation between
    adjacent samples for sub-second precision).
    """
    t_list = [float(ti) for ti in t]
    v_ms = [float(vi) / 3.6 for vi in speed_kmh]
    a_list = [float(ai) for ai in accel_ms2]
    n = len(t_list)
    if not (n == len(v_ms) == len(a_list)):
        raise ValueError("t, speed_kmh, and accel_ms2 must have identical lengths.")
    if n < 2:
        raise ValueError("Discrete MVT requires at least 2 telemetry points.")
    duration = t_list[-1] - t_list[0]
    if duration <= 0.0:
        raise ValueError("Trip duration must be positive for MVT analysis.")

    avg_accel = (v_ms[-1] - v_ms[0]) / duration

    crossing_times: List[float] = []
    for i in range(n):
        diff_i = a_list[i] - avg_accel
        if abs(diff_i) <= 1e-9:
            crossing_times.append(t_list[i])
        elif i < n - 1:
            diff_next = a_list[i + 1] - avg_accel
            if diff_i * diff_next < 0.0:
                frac = -diff_i / (diff_next - diff_i)
                c_t = t_list[i] + frac * (t_list[i + 1] - t_list[i])
                crossing_times.append(c_t)

    # Deduplicate near-identical timestamps
    unique_crossings: List[float] = []
    for ct in sorted(crossing_times):
        if not unique_crossings or abs(ct - unique_crossings[-1]) > 1e-6:
            unique_crossings.append(ct)

    closest_idx = min(range(n), key=lambda i: abs(a_list[i] - avg_accel))
    primary_c = unique_crossings[0] if unique_crossings else t_list[closest_idx]

    return {
        "interval": (t_list[0], t_list[-1]),
        "v_start_ms": v_ms[0],
        "v_end_ms": v_ms[-1],
        "avg_accel_ms2": avg_accel,
        "crossing_times_sec": unique_crossings,
        "primary_c_sec": primary_c,
        "closest_sample_index": closest_idx,
        "closest_sample_time_sec": t_list[closest_idx],
        "closest_sample_accel_ms2": a_list[closest_idx],
        "verified": len(unique_crossings) > 0 or abs(a_list[closest_idx] - avg_accel) < 0.05,
    }
