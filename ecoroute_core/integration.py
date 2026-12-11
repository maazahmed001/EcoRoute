"""From-scratch numerical integration algorithms (GSL-321 Labs 9 & 10).

Implements SRS FR-07.1 - FR-07.3, Section 2.4, and NFR-03 without black-box solvers:
- Lab 9: Trapezoidal Rule & Simpson's 1/3 Rule (with odd-n 1-segment Trapezoidal fallback).
- Lab 10: Simpson's 3/8 Rule (with automatic high-order 3/8 + 1/3 composite fallback
  for arbitrary n >= 2) & Unequal-Segment Trapezoidal Rule for raw irregular CSV logs.
- EV Distance (km), Gross/Regen/Net Energy (kWh), Wh/km, and 4-method comparison helper.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from ecoroute_core.interpolation import UNIFORM_SPACING_TOL, _validate_uniform_grid
from ecoroute_core.types import IntegrationResult


def _resolve_discrete_or_callable(
    x_or_f: Union[Sequence[float], Callable[[float], float]],
    y_or_a: Union[Sequence[float], float],
    b: Optional[float] = None,
    n: Optional[int] = None,
    require_uniform: bool = True,
) -> Tuple[List[float], List[float], Optional[float]]:
    """Support either discrete arrays ``(x, y)`` or callable ``(f, a, b, n)``."""
    if callable(x_or_f):
        if b is None or n is None:
            raise ValueError("Callable integration requires arguments (f, a, b, n).")
        a_f = float(y_or_a)  # type: ignore[arg-type]
        b_f = float(b)
        n_int = int(n)
        if n_int < 1:
            raise ValueError(f"Number of subintervals n must be >= 1, got {n_int}.")
        if not (math.isfinite(a_f) and math.isfinite(b_f)):
            raise ValueError("Integration bounds a and b must be finite.")
        if b_f <= a_f:
            raise ValueError(f"Upper bound b ({b_f}) must be greater than lower bound a ({a_f}).")
        h = (b_f - a_f) / n_int
        xs = [a_f + k * h for k in range(n_int + 1)]
        ys = [float(x_or_f(xi)) for xi in xs]
        for idx, yi in enumerate(ys):
            if not math.isfinite(yi):
                raise ValueError(f"Callable returned non-finite value at x={xs[idx]} (index {idx}).")
        return xs, ys, h

    if not isinstance(y_or_a, Sequence) or isinstance(y_or_a, (str, bytes)):
        raise TypeError("When passing discrete x array, y must also be a numeric sequence.")

    xs = [float(v) for v in x_or_f]
    ys = [float(v) for v in y_or_a]
    if len(xs) != len(ys):
        raise ValueError(f"x and y must have identical length (got {len(xs)} vs {len(ys)}).")
    if len(xs) < 2:
        raise ValueError(f"Integration requires at least 2 points (got {len(xs)}).")
    for idx, (xi, yi) in enumerate(zip(xs, ys)):
        if not (math.isfinite(xi) and math.isfinite(yi)):
            raise ValueError(f"Non-finite value at index {idx}: ({xi}, {yi}).")
    for i in range(len(xs) - 1):
        if xs[i + 1] <= xs[i]:
            raise ValueError(
                f"x values must be strictly increasing (got x[{i + 1}]={xs[i + 1]} <= x[{i}]={xs[i]})."
            )

    h_val: Optional[float] = None
    if require_uniform:
        h_val = _validate_uniform_grid(xs, tol=UNIFORM_SPACING_TOL)
    return xs, ys, h_val


def _trapezoidal_slice(y: Sequence[float], start: int, end: int, h: float) -> float:
    """Apply composite Trapezoidal Rule on indices [start, end] inclusive."""
    m = end - start
    if m < 1:
        return 0.0
    interior = sum(y[i] for i in range(start + 1, end))
    return (h / 2.0) * (y[start] + 2.0 * interior + y[end])


def _simpson_1_3_slice(y: Sequence[float], start: int, end: int, h: float) -> float:
    """Apply composite Simpson's 1/3 Rule on indices [start, end] inclusive (even interval count)."""
    m = end - start
    if m <= 0 or m % 2 != 0:
        raise ValueError(f"Simpson's 1/3 slice requires positive even intervals, got {m}.")
    odd_sum = sum(y[start + k] for k in range(1, m, 2))
    even_sum = sum(y[start + k] for k in range(2, m, 2))
    return (h / 3.0) * (y[start] + 4.0 * odd_sum + 2.0 * even_sum + y[end])


def _simpson_3_8_slice(y: Sequence[float], start: int, end: int, h: float) -> float:
    """Apply composite Simpson's 3/8 Rule on indices [start, end] inclusive (multiple of 3)."""
    m = end - start
    if m <= 0 or m % 3 != 0:
        raise ValueError(f"Simpson's 3/8 slice requires positive multiple-of-3 intervals, got {m}.")
    non_mult3_sum = 0.0
    mult3_sum = 0.0
    for k in range(1, m):
        if k % 3 == 0:
            mult3_sum += y[start + k]
        else:
            non_mult3_sum += y[start + k]
    return (3.0 * h / 8.0) * (y[start] + 3.0 * non_mult3_sum + 2.0 * mult3_sum + y[end])


# ======================================================================
# Lab 9: Trapezoidal Rule & Simpson's 1/3 Rule
# ======================================================================


def trapezoidal(
    x: Union[Sequence[float], Callable[[float], float]],
    y: Union[Sequence[float], float],
    b: Optional[float] = None,
    n: Optional[int] = None,
) -> IntegrationResult:
    """Compute definite integral using the uniform Composite Trapezoidal Rule (Lab 9).

    Supports both discrete uniform arrays ``trapezoidal(x, y)`` and callable
    functions ``trapezoidal(f, a, b, n)``.
    """
    xs, ys, h = _resolve_discrete_or_callable(x, y, b=b, n=n, require_uniform=True)
    assert h is not None
    intervals = len(xs) - 1
    val = _trapezoidal_slice(ys, 0, intervals, h)
    return IntegrationResult(
        method="trapezoidal",
        value=val,
        num_intervals=intervals,
        step_h=h,
        fallback_used=False,
        sub_rules=[f"trapezoidal ({intervals} intervals)"],
    )


def simpson_one_third(
    x: Union[Sequence[float], Callable[[float], float]],
    y: Union[Sequence[float], float],
    b: Optional[float] = None,
    n: Optional[int] = None,
) -> IntegrationResult:
    """Compute definite integral using Simpson's 1/3 Rule with odd-n fallback (Lab 9).

    When ``n`` is even, applies pure Simpson's 1/3 across all intervals.
    When ``n`` is odd, applies Simpson's 1/3 on the first ``n - 1`` intervals
    and a 1-segment Trapezoidal tail on the final interval, recording the exact
    composition in ``sub_rules``.
    """
    xs, ys, h = _resolve_discrete_or_callable(x, y, b=b, n=n, require_uniform=True)
    assert h is not None
    intervals = len(xs) - 1

    if intervals == 1:
        val = _trapezoidal_slice(ys, 0, 1, h)
        return IntegrationResult(
            method="simpson_1_3",
            value=val,
            num_intervals=intervals,
            step_h=h,
            fallback_used=True,
            sub_rules=["trapezoidal (1 interval)"],
            metadata={"note": "Only 1 interval available; fell back to Trapezoidal Rule."},
        )

    if intervals % 2 == 0:
        val = _simpson_1_3_slice(ys, 0, intervals, h)
        return IntegrationResult(
            method="simpson_1_3",
            value=val,
            num_intervals=intervals,
            step_h=h,
            fallback_used=False,
            sub_rules=[f"simpson_1_3 ({intervals} intervals)"],
        )

    # Odd n >= 3: composite Simpson 1/3 on [0, n-1] + Trapezoidal tail on [n-1, n]
    main_val = _simpson_1_3_slice(ys, 0, intervals - 1, h)
    tail_val = _trapezoidal_slice(ys, intervals - 1, intervals, h)
    return IntegrationResult(
        method="simpson_1_3",
        value=main_val + tail_val,
        num_intervals=intervals,
        step_h=h,
        fallback_used=True,
        sub_rules=[
            f"simpson_1_3 ({intervals - 1} intervals)",
            "trapezoidal (1 interval)",
        ],
        metadata={"note": f"Odd interval count n={intervals}; applied 1-segment Trapezoidal tail."},
    )


# ======================================================================
# Lab 10: Simpson's 3/8 Rule & Unequal-Segment Trapezoidal Rule
# ======================================================================


def simpson_three_eighth(
    x: Union[Sequence[float], Callable[[float], float]],
    y: Union[Sequence[float], float],
    b: Optional[float] = None,
    n: Optional[int] = None,
) -> IntegrationResult:
    """Compute definite integral using Simpson's 3/8 Rule with composite fallback (Lab 10).

    Handles any interval count ``n >= 1`` cleanly:
    - ``n % 3 == 0``: pure Simpson's 3/8 Rule.
    - ``n % 3 == 2`` (``n >= 2``): Simpson's 3/8 on ``n - 2`` intervals + Simpson's 1/3 on last 2
      (preserves full O(h^4) accuracy and exactness on cubic polynomials).
    - ``n % 3 == 1`` and ``n >= 4``: Simpson's 3/8 on ``n - 4`` intervals + Simpson's 1/3 on last 4
      (preserves full O(h^4) accuracy and exactness on cubic polynomials).
    - ``n == 1``: 1-segment Trapezoidal tail.
    """
    xs, ys, h = _resolve_discrete_or_callable(x, y, b=b, n=n, require_uniform=True)
    assert h is not None
    intervals = len(xs) - 1
    rem = intervals % 3

    if rem == 0:
        val = _simpson_3_8_slice(ys, 0, intervals, h)
        return IntegrationResult(
            method="simpson_3_8",
            value=val,
            num_intervals=intervals,
            step_h=h,
            fallback_used=False,
            sub_rules=[f"simpson_3_8 ({intervals} intervals)"],
        )

    if intervals == 1:
        val = _trapezoidal_slice(ys, 0, 1, h)
        return IntegrationResult(
            method="simpson_3_8",
            value=val,
            num_intervals=intervals,
            step_h=h,
            fallback_used=True,
            sub_rules=["trapezoidal (1 interval)"],
            metadata={"note": "Only 1 interval available; fell back to Trapezoidal Rule."},
        )

    if rem == 2:
        # Split into (intervals - 2) by 3/8 + 2 by 1/3
        split = intervals - 2
        sub_rules: List[str] = []
        total = 0.0
        if split > 0:
            total += _simpson_3_8_slice(ys, 0, split, h)
            sub_rules.append(f"simpson_3_8 ({split} intervals)")
        total += _simpson_1_3_slice(ys, split, intervals, h)
        sub_rules.append("simpson_1_3 (2 intervals)")
        return IntegrationResult(
            method="simpson_3_8",
            value=total,
            num_intervals=intervals,
            step_h=h,
            fallback_used=True,
            sub_rules=sub_rules,
            metadata={"note": f"n={intervals} (mod 3 == 2); combined 3/8 + 1/3 tail to keep O(h^4)."},
        )

    # rem == 1 and intervals >= 4: split into (intervals - 4) by 3/8 + 4 by 1/3
    split = intervals - 4
    sub_rules = []
    total = 0.0
    if split > 0:
        total += _simpson_3_8_slice(ys, 0, split, h)
        sub_rules.append(f"simpson_3_8 ({split} intervals)")
    total += _simpson_1_3_slice(ys, split, intervals, h)
    sub_rules.append("simpson_1_3 (4 intervals)")
    return IntegrationResult(
        method="simpson_3_8",
        value=total,
        num_intervals=intervals,
        step_h=h,
        fallback_used=True,
        sub_rules=sub_rules,
        metadata={"note": f"n={intervals} (mod 3 == 1); combined 3/8 + 1/3 tail to keep O(h^4)."},
    )


def trapezoidal_unequal(
    x: Sequence[float],
    y: Sequence[float],
) -> IntegrationResult:
    """Integrate unevenly spaced telemetry directly via Unequal-Segment Trapezoidal Rule (Lab 10).

    Formula:
        I = sum_{i=0}^{n-1} 0.5 * (x_{i+1} - x_i) * (y_i + y_{i+1})
    """
    xs, ys, _ = _resolve_discrete_or_callable(x, y, require_uniform=False)
    intervals = len(xs) - 1
    total = 0.0
    gaps: List[float] = []
    for i in range(intervals):
        dx = xs[i + 1] - xs[i]
        gaps.append(dx)
        total += 0.5 * dx * (ys[i] + ys[i + 1])

    return IntegrationResult(
        method="trapezoidal_unequal",
        value=total,
        num_intervals=intervals,
        step_h=None,
        fallback_used=False,
        sub_rules=[f"trapezoidal_unequal ({intervals} segments)"],
        metadata={
            "min_segment": min(gaps),
            "max_segment": max(gaps),
            "mean_segment": sum(gaps) / len(gaps),
        },
    )


# ======================================================================
# EV Trip Distance & Energy Integration Helpers (FR-07.3)
# ======================================================================


def _dispatch_integrator(method: str) -> Callable[[Sequence[float], Sequence[float]], IntegrationResult]:
    key = method.strip().lower()
    mapping = {
        "trapezoidal": trapezoidal,
        "simpson_1_3": simpson_one_third,
        "simpson_one_third": simpson_one_third,
        "simpson_3_8": simpson_three_eighth,
        "simpson_three_eighth": simpson_three_eighth,
        "trapezoidal_unequal": trapezoidal_unequal,
        "unequal": trapezoidal_unequal,
    }
    if key not in mapping:
        raise ValueError(
            f"Unsupported integration method '{method}'. "
            "Valid options: 'trapezoidal', 'simpson_1_3', 'simpson_3_8', 'trapezoidal_unequal'."
        )
    return mapping[key]


def compute_trip_energy_metrics(
    t: Sequence[float],
    speed_kmh: Sequence[float],
    p_batt_kw: Sequence[float],
    method: str = "simpson_1_3",
    p_regen_kw: Optional[Sequence[float]] = None,
) -> Dict[str, Any]:
    """Integrate trip distance (km) and EV battery energies (kWh) with a chosen rule (FR-07.3).

    - Distance (km) = integral(speed_kmh dt) / 3600
    - Net energy (kWh) = integral(p_batt_kw dt) / 3600
    - Regenerated energy (kWh) = integral(-p_regen_kw dt) / 3600 (if p_regen_kw supplied)
      else integral(max(0, -p_batt_kw) dt) / 3600
    - Gross traction + AC energy (kWh) = net_energy_kwh + regen_energy_kwh
    - Average consumption (Wh/km) = (net_energy_kwh * 1000) / distance_km
    """
    integrator = _dispatch_integrator(method)
    dist_res = integrator(t, speed_kmh)
    net_res = integrator(t, p_batt_kw)

    distance_km = dist_res.value / 3600.0
    net_energy_kwh = net_res.value / 3600.0

    if p_regen_kw is not None:
        regen_series = [max(0.0, -float(p)) for p in p_regen_kw]
        regen_res = integrator(t, regen_series)
        regen_energy_kwh = regen_res.value / 3600.0
        gross_energy_kwh = net_energy_kwh + regen_energy_kwh
    else:
        gross_series = [max(0.0, float(p)) for p in p_batt_kw]
        regen_series = [max(0.0, -float(p)) for p in p_batt_kw]
        gross_energy_kwh = integrator(t, gross_series).value / 3600.0
        regen_energy_kwh = integrator(t, regen_series).value / 3600.0

    wh_per_km = (net_energy_kwh * 1000.0) / distance_km if distance_km > 1e-12 else 0.0

    return {
        "method": dist_res.method,
        "distance_km": distance_km,
        "gross_energy_kwh": gross_energy_kwh,
        "regen_energy_kwh": regen_energy_kwh,
        "net_energy_kwh": net_energy_kwh,
        "wh_per_km": wh_per_km,
        "num_intervals": dist_res.num_intervals,
        "fallback_used": dist_res.fallback_used,
        "sub_rules": dist_res.sub_rules,
        "distance_result": dist_res,
        "net_energy_result": net_res,
    }


def compare_integration_methods(
    t_uniform: Sequence[float],
    speed_uniform_kmh: Sequence[float],
    p_batt_uniform_kw: Sequence[float],
    t_raw: Optional[Sequence[float]] = None,
    speed_raw_kmh: Optional[Sequence[float]] = None,
    p_batt_raw_kw: Optional[Sequence[float]] = None,
    p_regen_uniform_kw: Optional[Sequence[float]] = None,
) -> List[Dict[str, Any]]:
    """Build the 4-method integration comparison table (FR-07.3, Lab 9 & Lab 10).

    Compares Trapezoidal, Simpson's 1/3, Simpson's 3/8 (on the uniform resampled
    grid) and Unequal-Segment Trapezoidal (directly on raw irregular telemetry
    when provided, or on the uniform grid otherwise).
    """
    rows: List[Dict[str, Any]] = []
    for method_key, label in [
        ("trapezoidal", "Trapezoidal Rule (Lab 9)"),
        ("simpson_1_3", "Simpson's 1/3 Rule (Lab 9)"),
        ("simpson_3_8", "Simpson's 3/8 Rule (Lab 10)"),
    ]:
        m = compute_trip_energy_metrics(
            t_uniform,
            speed_uniform_kmh,
            p_batt_uniform_kw,
            method=method_key,
            p_regen_kw=p_regen_uniform_kw,
        )
        m["label"] = label
        rows.append(m)

    # 4th method: Unequal-Segment Trapezoidal directly on raw uneven logs if supplied
    if t_raw is not None and speed_raw_kmh is not None:
        raw_dist = trapezoidal_unequal(t_raw, speed_raw_kmh)
        raw_dist_km = raw_dist.value / 3600.0
        if p_batt_raw_kw is not None:
            raw_metrics = compute_trip_energy_metrics(
                t_raw,
                speed_raw_kmh,
                p_batt_raw_kw,
                method="trapezoidal_unequal",
            )
            raw_metrics["label"] = "Unequal Segments (Raw CSV, Lab 10)"
            rows.append(raw_metrics)
        else:
            # Raw CSV has speed only; integrate raw distance directly and note energy is N/A
            rows.append(
                {
                    "method": "trapezoidal_unequal",
                    "label": "Unequal Segments (Raw CSV, Lab 10)",
                    "distance_km": raw_dist_km,
                    "gross_energy_kwh": None,
                    "regen_energy_kwh": None,
                    "net_energy_kwh": None,
                    "wh_per_km": None,
                    "num_intervals": raw_dist.num_intervals,
                    "fallback_used": False,
                    "sub_rules": raw_dist.sub_rules,
                    "distance_result": raw_dist,
                    "net_energy_result": None,
                }
            )
    else:
        unequal_m = compute_trip_energy_metrics(
            t_uniform,
            speed_uniform_kmh,
            p_batt_uniform_kw,
            method="trapezoidal_unequal",
            p_regen_kw=p_regen_uniform_kw,
        )
        unequal_m["label"] = "Unequal Segments (Lab 10)"
        rows.append(unequal_m)

    # Attach relative distance/energy delta vs Simpson's 1/3 reference
    ref_dist = rows[1]["distance_km"]
    ref_energy = rows[1]["net_energy_kwh"]
    for row in rows:
        if ref_dist and abs(ref_dist) > 1e-12:
            row["distance_diff_pct"] = 100.0 * (row["distance_km"] - ref_dist) / ref_dist
        else:
            row["distance_diff_pct"] = 0.0
        if row["net_energy_kwh"] is not None and ref_energy and abs(ref_energy) > 1e-12:
            row["energy_diff_pct"] = 100.0 * (row["net_energy_kwh"] - ref_energy) / ref_energy
        else:
            row["energy_diff_pct"] = None

    return rows
