"""From-scratch numerical differentiation algorithms (GSL-321 Lab 8).

Implements SRS FR-05.1 - FR-05.3 and Section 2.4 (corrected manual formula):
- Newton's Forward Differentiation:  (1/h) * sum_{i=1}^{k} (-1)^(i-1) * Delta^i y_idx / i
- Newton's Backward Differentiation: (1/h) * sum_{i=1}^{k} Nabla^i y_idx / i
- Full uniform series differentiation a(t) = dv/dt with automatic forward -> backward
  boundary switching and hard-acceleration / regenerative-braking event detection.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

from ecoroute_core.interpolation import (
    UNIFORM_SPACING_TOL,
    _validate_uniform_grid,
    _validate_xy_nodes,
    backward_difference_table,
    forward_difference_table,
)
from ecoroute_core.types import DifferentiationResult

DEFAULT_HARD_ACCEL_MS2 = 2.5
DEFAULT_REGEN_BRAKE_MS2 = -0.5


def newton_forward_diff(
    x: Sequence[float],
    y: Sequence[float],
    index: int = 0,
    order: int = 3,
) -> float:
    """Compute first derivative dy/dx at x[index] using corrected Newton Forward formula (Lab 8).

    Formula:
        dy/dx|_{x_index} = (1 / h) * sum_{i=1}^{order} (-1)^(i - 1) * (Delta^i y_index / i)

    Corrects the lab manual sample-code typo ``(Delta^i y)**i / i`` to ``Delta^i y / i``.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    h = _validate_uniform_grid(x_list, tol=UNIFORM_SPACING_TOL)
    n = len(x_list)

    if index < 0:
        index += n
    if not (0 <= index < n):
        raise IndexError(f"Index {index} out of bounds for series of length {n}.")
    if order < 1:
        raise ValueError(f"Differentiation order must be >= 1, got {order}.")
    max_order = n - 1 - index
    if order > max_order:
        raise ValueError(
            f"Forward differentiation of order {order} at index {index} requires "
            f"at least {index + order + 1} points (only {n} provided; max order here is {max_order})."
        )

    sub_y = y_list[index : index + order + 1]
    table = forward_difference_table(sub_y)

    series_sum = 0.0
    for i in range(1, order + 1):
        diff_val = table[0][i]
        assert diff_val is not None
        sign = 1.0 if (i % 2 == 1) else -1.0
        series_sum += sign * (diff_val / i)
    return series_sum / h


def newton_backward_diff(
    x: Sequence[float],
    y: Sequence[float],
    index: int = -1,
    order: int = 3,
) -> float:
    """Compute first derivative dy/dx at x[index] using corrected Newton Backward formula (Lab 8).

    Formula:
        dy/dx|_{x_index} = (1 / h) * sum_{i=1}^{order} (Nabla^i y_index / i)
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    h = _validate_uniform_grid(x_list, tol=UNIFORM_SPACING_TOL)
    n = len(x_list)

    if index < 0:
        index += n
    if not (0 <= index < n):
        raise IndexError(f"Index {index} out of bounds for series of length {n}.")
    if order < 1:
        raise ValueError(f"Differentiation order must be >= 1, got {order}.")
    if order > index:
        raise ValueError(
            f"Backward differentiation of order {order} at index {index} requires "
            f"index >= {order} (max order here is {index})."
        )

    sub_y = y_list[index - order : index + 1]
    table = backward_difference_table(sub_y)

    series_sum = 0.0
    for i in range(1, order + 1):
        diff_val = table[order][i]
        assert diff_val is not None
        series_sum += diff_val / i
    return series_sum / h


def detect_acceleration_events(
    t: Sequence[float],
    accel_ms2: Sequence[float],
    hard_accel_threshold: float = DEFAULT_HARD_ACCEL_MS2,
    regen_threshold: float = DEFAULT_REGEN_BRAKE_MS2,
) -> Dict[str, List[Dict[str, float]]]:
    """Identify hard-acceleration (a > 2.5 m/s^2) and regenerative braking (a < -0.5 m/s^2) points."""
    hard_accel: List[Dict[str, float]] = []
    regen_brake: List[Dict[str, float]] = []
    for idx, (ti, ai) in enumerate(zip(t, accel_ms2)):
        if ai > hard_accel_threshold:
            hard_accel.append({"index": idx, "time_sec": float(ti), "accel_ms2": float(ai)})
        elif ai < regen_threshold:
            regen_brake.append({"index": idx, "time_sec": float(ti), "accel_ms2": float(ai)})
    return {
        "hard_acceleration": hard_accel,
        "regenerative_braking": regen_brake,
    }


def differentiate_series(
    t: Sequence[float],
    v: Sequence[float],
    order: int = 3,
    input_unit: str = "ms",
    hard_accel_threshold: float = DEFAULT_HARD_ACCEL_MS2,
    regen_threshold: float = DEFAULT_REGEN_BRAKE_MS2,
) -> DifferentiationResult:
    """Differentiate a uniformly sampled series y(t) across all timestamps (Lab 8).

    Switches seamlessly from Newton Forward Differentiation (leading & interior points)
    to Newton Backward Differentiation (trailing points where fewer than ``order``
    forward points remain).

    Args:
        t: Uniformly spaced timestamps.
        v: Dependent series (e.g., speed). By default treated as raw units (``"ms"``)
           so pure mathematical calls compute exact ``dv/dt``. Pass ``input_unit="kmh"``
           to automatically convert speed from km/h to m/s before computing m/s^2.
        order: Difference order ``k`` (typically 1, 2, 3, or 4; automatically capped at ``n - 1``).
        input_unit: ``"ms"`` (no scaling) or ``"kmh"`` (divide by 3.6 before differentiating).
        hard_accel_threshold: Acceleration threshold (m/s^2) for hard-acceleration flags.
        regen_threshold: Deceleration threshold (m/s^2) for regenerative-braking flags.

    Returns:
        ``DifferentiationResult`` containing derivative values, method per point, and event indices.
    """
    t_list, v_raw = _validate_xy_nodes(t, v, min_points=2)
    h = _validate_uniform_grid(t_list, tol=UNIFORM_SPACING_TOL)
    if order < 1:
        raise ValueError(f"Differentiation order must be >= 1, got {order}.")

    unit_clean = input_unit.strip().lower()
    if unit_clean in {"kmh", "km/h"}:
        y_list = [val / 3.6 for val in v_raw]
    elif unit_clean in {"ms", "m/s", "raw"}:
        y_list = v_raw
    else:
        raise ValueError(f"Unsupported input_unit '{input_unit}'. Use 'ms' or 'kmh'.")

    n = len(t_list)
    eff_order = min(int(order), n - 1)

    derivs: List[float] = []
    methods_used: List[str] = []

    for i in range(n):
        if i + eff_order < n:
            d_val = newton_forward_diff(t_list, y_list, index=i, order=eff_order)
            methods_used.append("forward")
        else:
            d_val = newton_backward_diff(t_list, y_list, index=i, order=eff_order)
            methods_used.append("backward")
        # Clean floating-point -0.0 noise
        if math.isclose(d_val, 0.0, abs_tol=1e-15):
            d_val = 0.0
        derivs.append(d_val)

    hard_idx = [i for i, a in enumerate(derivs) if a > hard_accel_threshold]
    regen_idx = [i for i, a in enumerate(derivs) if a < regen_threshold]

    return DifferentiationResult(
        method="newton_forward_backward_diff",
        order=eff_order,
        step_h=h,
        t=t_list,
        values=derivs,
        methods_used=methods_used,
        hard_accel_indices=hard_idx,
        regen_brake_indices=regen_idx,
        metadata={
            "input_unit": unit_clean,
            "hard_accel_count": len(hard_idx),
            "regen_brake_count": len(regen_idx),
            "peak_accel": max(derivs),
            "peak_decel": min(derivs),
        },
    )
