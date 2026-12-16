"""From-scratch numerical interpolation algorithms (GSL-321 Labs 6 & 7).

Implements SRS FR-03 and FR-04 without black-box interpolation libraries:
- Lab 6: Forward/Backward Difference Tables, Newton's Forward & Backward Interpolation.
- Lab 7: Divided Difference Table, Newton's Divided Difference Interpolation (windowed
  cubic default for Runge's phenomenon protection & global toggle), Lagrange
  Interpolation, uniform grid resampling, and windowed-vs-global Runge comparison.
"""

from __future__ import annotations

import math
import numbers
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union


def _is_scalar_query(x_q: Any) -> bool:
    """Return True if x_q is a real scalar (including NumPy scalars) and not a bool."""
    return isinstance(x_q, numbers.Real) and not isinstance(x_q, bool)

from ecoroute_core.types import InterpolationResult

UNIFORM_SPACING_TOL = 1e-6
DISTINCT_NODE_TOL = 1e-12


def _validate_xy_nodes(
    x: Sequence[float],
    y: Sequence[float],
    min_points: int = 2,
) -> Tuple[List[float], List[float]]:
    """Validate paired (x, y) arrays for length, finiteness, and distinct x-nodes."""
    x_list = [float(v) for v in x]
    y_list = [float(v) for v in y]
    if len(x_list) != len(y_list):
        raise ValueError(f"x and y must have identical length (got {len(x_list)} vs {len(y_list)}).")
    if len(x_list) < min_points:
        raise ValueError(f"At least {min_points} data points are required (got {len(x_list)}).")
    for idx, (xi, yi) in enumerate(zip(x_list, y_list)):
        if not (math.isfinite(xi) and math.isfinite(yi)):
            raise ValueError(f"Non-finite value at index {idx}: ({xi}, {yi}).")

    sorted_x = sorted(x_list)
    for i in range(len(sorted_x) - 1):
        if abs(sorted_x[i + 1] - sorted_x[i]) <= DISTINCT_NODE_TOL:
            raise ValueError(
                f"Duplicate or nearly identical x-nodes detected near x={sorted_x[i]} "
                "(would cause division by zero)."
            )
    return x_list, y_list


def _validate_uniform_grid(x: Sequence[float], tol: float = UNIFORM_SPACING_TOL) -> float:
    """Validate strictly uniform spacing h in x within tolerance tol and return h."""
    if len(x) < 2:
        raise ValueError("Uniform grid requires at least 2 points.")
    h = float(x[1]) - float(x[0])
    if abs(h) <= DISTINCT_NODE_TOL:
        raise ValueError("Uniform grid spacing h must be non-zero.")
    for i in range(1, len(x) - 1):
        step = float(x[i + 1]) - float(x[i])
        if abs(step - h) > tol:
            raise ValueError(
                f"Grid is not uniformly spaced within {tol:g}: "
                f"expected h={h:.8g}, found {step:.8g} at interval {i}."
            )
    return h


def _select_window(
    x: List[float],
    y: List[float],
    x_q: float,
    window: Optional[int],
) -> Tuple[List[float], List[float]]:
    """Select local consecutive bracketing nodes around x_q (or all nodes if window is None)."""
    n = len(x)
    if window is None or window >= n:
        return list(x), list(y)
    if window < 2:
        raise ValueError(f"Interpolation window size must be >= 2 or None, got {window}.")

    # Sort pairs by x so local bracketing is always well-ordered
    pairs = sorted(zip(x, y), key=lambda p: p[0])
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]

    # Locate first index where xs[pos] >= x_q
    pos = 0
    while pos < n and xs[pos] < x_q:
        pos += 1

    half = window // 2
    start = pos - half
    if start < 0:
        start = 0
    if start + window > n:
        start = n - window
    end = start + window
    return xs[start:end], ys[start:end]


# ======================================================================
# Lab 6: Newton's Forward & Backward Difference Tables & Interpolation
# ======================================================================


def forward_difference_table(y: Sequence[float]) -> List[List[Optional[float]]]:
    """Build the Newton Forward Difference table Delta^k y_i.

    Returns an n x n nested list where ``table[i][k]`` stores ``Delta^k y_i``
    for ``0 <= i < n - k`` and ``None`` for undefined upper-right cells.
    """
    y_list = [float(v) for v in y]
    n = len(y_list)
    if n < 1:
        raise ValueError("y must contain at least 1 value.")
    table: List[List[Optional[float]]] = [[None] * n for _ in range(n)]
    for i in range(n):
        table[i][0] = y_list[i]
    for k in range(1, n):
        for i in range(n - k):
            prev_hi = table[i + 1][k - 1]
            prev_lo = table[i][k - 1]
            assert prev_hi is not None and prev_lo is not None
            table[i][k] = prev_hi - prev_lo
    return table


def backward_difference_table(y: Sequence[float]) -> List[List[Optional[float]]]:
    """Build the Newton Backward Difference table Nabla^k y_i.

    Returns an n x n nested list where ``table[i][k]`` stores ``Nabla^k y_i``
    for ``k <= i < n`` and ``None`` for undefined upper-right cells.
    """
    y_list = [float(v) for v in y]
    n = len(y_list)
    if n < 1:
        raise ValueError("y must contain at least 1 value.")
    table: List[List[Optional[float]]] = [[None] * n for _ in range(n)]
    for i in range(n):
        table[i][0] = y_list[i]
    for k in range(1, n):
        for i in range(k, n):
            curr = table[i][k - 1]
            prev = table[i - 1][k - 1]
            assert curr is not None and prev is not None
            table[i][k] = curr - prev
    return table


def _eval_newton_forward_scalar(
    x0: float,
    h: float,
    top_diffs: List[float],
    x_q: float,
) -> Tuple[float, float]:
    u = (x_q - x0) / h
    result = top_diffs[0]
    u_term = 1.0
    fact = 1.0
    for k in range(1, len(top_diffs)):
        u_term *= u - (k - 1)
        fact *= k
        result += (u_term / fact) * top_diffs[k]
    return result, u


def _eval_newton_backward_scalar(
    x_last: float,
    h: float,
    bottom_diffs: List[float],
    x_q: float,
) -> Tuple[float, float]:
    u = (x_q - x_last) / h
    result = bottom_diffs[0]
    u_term = 1.0
    fact = 1.0
    for k in range(1, len(bottom_diffs)):
        u_term *= u + (k - 1)
        fact *= k
        result += (u_term / fact) * bottom_diffs[k]
    return result, u


def newton_forward(
    x: Sequence[float],
    y: Sequence[float],
    x_q: Union[float, Sequence[float]],
) -> InterpolationResult:
    """Evaluate Newton's Forward Difference Interpolation on a uniform grid (Lab 6).

    Formula:
        P(x) = y_0 + sum_{k=1}^{n-1} [ u(u-1)...(u-k+1) / k! ] * Delta^k y_0,
        where u = (x - x_0) / h.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    h = _validate_uniform_grid(x_list)
    table = forward_difference_table(y_list)
    top_diffs = [float(table[0][k]) for k in range(len(x_list))]

    if _is_scalar_query(x_q):
        val, u = _eval_newton_forward_scalar(x_list[0], h, top_diffs, float(x_q))
        return InterpolationResult(
            method="newton_forward",
            query_x=float(x_q),
            value=val,
            difference_table=table,
            window_nodes_x=x_list,
            window_nodes_y=y_list,
            u_param=u,
            step_h=h,
        )

    queries = [float(q) for q in x_q]
    values = [_eval_newton_forward_scalar(x_list[0], h, top_diffs, q)[0] for q in queries]
    return InterpolationResult(
        method="newton_forward",
        query_x=queries,
        value=values,
        difference_table=table,
        window_nodes_x=x_list,
        window_nodes_y=y_list,
        step_h=h,
    )


def newton_backward(
    x: Sequence[float],
    y: Sequence[float],
    x_q: Union[float, Sequence[float]],
) -> InterpolationResult:
    """Evaluate Newton's Backward Difference Interpolation on a uniform grid (Lab 6).

    Formula:
        P(x) = y_{n-1} + sum_{k=1}^{n-1} [ u(u+1)...(u+k-1) / k! ] * Nabla^k y_{n-1},
        where u = (x - x_{n-1}) / h.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    h = _validate_uniform_grid(x_list)
    table = backward_difference_table(y_list)
    n = len(x_list)
    bottom_diffs = [float(table[n - 1][k]) for k in range(n)]

    if _is_scalar_query(x_q):
        val, u = _eval_newton_backward_scalar(x_list[-1], h, bottom_diffs, float(x_q))
        return InterpolationResult(
            method="newton_backward",
            query_x=float(x_q),
            value=val,
            difference_table=table,
            window_nodes_x=x_list,
            window_nodes_y=y_list,
            u_param=u,
            step_h=h,
        )

    queries = [float(q) for q in x_q]
    values = [_eval_newton_backward_scalar(x_list[-1], h, bottom_diffs, q)[0] for q in queries]
    return InterpolationResult(
        method="newton_backward",
        query_x=queries,
        value=values,
        difference_table=table,
        window_nodes_x=x_list,
        window_nodes_y=y_list,
        step_h=h,
    )


# ======================================================================
# Lab 7: Newton's Divided Difference & Lagrange Interpolation
# ======================================================================


def divided_difference_table(
    x: Sequence[float],
    y: Sequence[float],
) -> List[List[Optional[float]]]:
    """Build the 2D Newton Divided Difference table for arbitrary unevenly spaced nodes.

    ``table[i][k]`` stores ``f[x_i, x_{i+1}, ..., x_{i+k}]`` for ``0 <= i < n - k``,
    and ``None`` for undefined upper-right entries.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    n = len(x_list)
    table: List[List[Optional[float]]] = [[None] * n for _ in range(n)]
    for i in range(n):
        table[i][0] = y_list[i]

    for k in range(1, n):
        for i in range(n - k):
            hi = table[i + 1][k - 1]
            lo = table[i][k - 1]
            assert hi is not None and lo is not None
            denom = x_list[i + k] - x_list[i]
            if abs(denom) <= DISTINCT_NODE_TOL:
                raise ValueError(f"Zero denominator in divided difference between x[{i}] and x[{i + k}].")
            table[i][k] = (hi - lo) / denom
    return table


def _eval_divided_diff_from_table(
    wx: List[float],
    table: List[List[Optional[float]]],
    x_q: float,
) -> float:
    """Evaluate Newton's divided difference polynomial at x_q using Horner-like product accumulation."""
    n = len(wx)
    result = float(table[0][0])
    prod = 1.0
    for k in range(1, n):
        prod *= x_q - wx[k - 1]
        coeff = table[0][k]
        assert coeff is not None
        result += coeff * prod
    return result


def newton_divided_diff(
    x: Sequence[float],
    y: Sequence[float],
    x_q: Union[float, Sequence[float]],
    window: Optional[int] = 4,
) -> InterpolationResult:
    """Evaluate Newton's Divided Difference Interpolation (Lab 7).

    Defaults to local 4-point windowed cubic interpolation to guard against
    Runge's phenomenon on long irregular drive cycles. Pass ``window=None``
    for global N-point polynomial evaluation.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    is_global = window is None or window >= len(x_list)

    if _is_scalar_query(x_q):
        q_val = float(x_q)
        wx, wy = _select_window(x_list, y_list, q_val, window)
        table = divided_difference_table(wx, wy)
        val = _eval_divided_diff_from_table(wx, table, q_val)
        return InterpolationResult(
            method="divided_diff_global" if is_global else "divided_diff_windowed",
            query_x=q_val,
            value=val,
            difference_table=table,
            window_nodes_x=wx,
            window_nodes_y=wy,
            window_size=None if is_global else len(wx),
        )

    queries = [float(q) for q in x_q]
    if is_global:
        table = divided_difference_table(x_list, y_list)
        values = [_eval_divided_diff_from_table(x_list, table, q) for q in queries]
        return InterpolationResult(
            method="divided_diff_global",
            query_x=queries,
            value=values,
            difference_table=table,
            window_nodes_x=x_list,
            window_nodes_y=y_list,
            window_size=None,
        )

    # Windowed evaluation for a sequence of query points (cache window tables)
    cache: Dict[Tuple[float, ...], Tuple[List[float], List[List[Optional[float]]]]] = {}
    values: List[float] = []
    last_table: Optional[List[List[Optional[float]]]] = None
    for q in queries:
        wx, wy = _select_window(x_list, y_list, q, window)
        key = tuple(wx)
        if key not in cache:
            cache[key] = (wx, divided_difference_table(wx, wy))
        cached_wx, cached_table = cache[key]
        last_table = cached_table
        values.append(_eval_divided_diff_from_table(cached_wx, cached_table, q))

    return InterpolationResult(
        method="divided_diff_windowed",
        query_x=queries,
        value=values,
        difference_table=last_table,
        window_size=min(int(window), len(x_list)),
    )


def _eval_lagrange_scalar(
    wx: List[float],
    wy: List[float],
    x_q: float,
) -> Tuple[float, List[float]]:
    """Compute Lagrange interpolated value and basis weights L_i(x_q)."""
    m = len(wx)
    weights: List[float] = []
    total = 0.0
    for i in range(m):
        xi = wx[i]
        li = 1.0
        for j in range(m):
            if i == j:
                continue
            denom = xi - wx[j]
            if abs(denom) <= DISTINCT_NODE_TOL:
                raise ValueError(f"Duplicate x-node encountered in Lagrange basis at x={xi}.")
            li *= (x_q - wx[j]) / denom
        weights.append(li)
        total += wy[i] * li
    return total, weights


def lagrange_interpolate(
    x: Sequence[float],
    y: Sequence[float],
    x_q: Union[float, Sequence[float]],
    window: Optional[int] = 4,
) -> InterpolationResult:
    """Evaluate nth-order Lagrange Interpolation (Lab 7).

    Supports local windowed cubic mode (default ``window=4``) and global mode
    (``window=None``). Returns both the interpolated value(s) and basis weights.
    """
    x_list, y_list = _validate_xy_nodes(x, y, min_points=2)
    is_global = window is None or window >= len(x_list)

    if _is_scalar_query(x_q):
        q_val = float(x_q)
        wx, wy = _select_window(x_list, y_list, q_val, window)
        val, weights = _eval_lagrange_scalar(wx, wy, q_val)
        return InterpolationResult(
            method="lagrange_global" if is_global else "lagrange_windowed",
            query_x=q_val,
            value=val,
            basis_weights=weights,
            window_nodes_x=wx,
            window_nodes_y=wy,
            window_size=None if is_global else len(wx),
        )

    queries = [float(q) for q in x_q]
    values: List[float] = []
    last_weights: Optional[List[float]] = None
    for q in queries:
        wx, wy = _select_window(x_list, y_list, q, window)
        val, weights = _eval_lagrange_scalar(wx, wy, q)
        values.append(val)
        last_weights = weights

    return InterpolationResult(
        method="lagrange_global" if is_global else "lagrange_windowed",
        query_x=queries,
        value=values,
        basis_weights=last_weights,
        window_size=None if is_global else min(int(window), len(x_list)),
    )


def resample_uniform(
    t: Sequence[float],
    v: Sequence[float],
    dt: float = 1.0,
    method: str = "divided_diff",
    window: Optional[int] = 4,
    clamp_non_negative: bool = False,
) -> InterpolationResult:
    """Resample an irregular drive cycle (t, v) onto a uniform time grid (FR-03.4).

    Args:
        t: Strictly increasing timestamps in seconds.
        v: Speed values corresponding to ``t``.
        dt: Target uniform time step in seconds (e.g., 0.5, 1.0, 2.0).
        method: ``"divided_diff"`` or ``"lagrange"``.
        window: Local window size (default 4 for cubic) or ``None`` for global polynomial.
        clamp_non_negative: If True, clamps interpolated speeds below 0 to 0.0.

    Returns:
        ``InterpolationResult`` with ``query_x = t_uniform`` and ``value = v_uniform``.
    """
    t_list, v_list = _validate_xy_nodes(t, v, min_points=2)
    dt_f = float(dt)
    if dt_f <= 0.0 or not math.isfinite(dt_f):
        raise ValueError(f"Uniform time step dt must be positive and finite, got {dt}.")

    # Ensure monotonic ascending timestamps
    for i in range(len(t_list) - 1):
        if t_list[i + 1] <= t_list[i]:
            raise ValueError("Timestamps t must be strictly increasing for resampling.")

    t_start = t_list[0]
    t_end = t_list[-1]
    span = t_end - t_start
    n_steps = int(round(span / dt_f))
    if n_steps < 1:
        raise ValueError(
            f"Time span ({span}s) is too short for resampling step dt={dt_f}s."
        )

    # Generate uniform grid with exact integer step indexing (no float drift)
    t_uniform = [t_start + k * dt_f for k in range(n_steps + 1)]
    if t_uniform[-1] > t_end + 1e-9:
        t_uniform = [tk for tk in t_uniform if tk <= t_end + 1e-9]

    method_clean = method.strip().lower()
    if method_clean in {"divided_diff", "newton_divided_diff", "divided_difference"}:
        res = newton_divided_diff(t_list, v_list, t_uniform, window=window)
    elif method_clean in {"lagrange"}:
        res = lagrange_interpolate(t_list, v_list, t_uniform, window=window)
    else:
        raise ValueError(
            f"Unsupported resampling method '{method}'. Choose 'divided_diff' or 'lagrange'."
        )

    v_uniform = list(res.value)
    if clamp_non_negative:
        v_uniform = [max(0.0, val) for val in v_uniform]

    res.value = v_uniform
    res.step_h = dt_f
    res.metadata.update(
        {
            "raw_points": len(t_list),
            "uniform_points": len(t_uniform),
            "clamped_non_negative": clamp_non_negative,
        }
    )
    return res


def compare_windowed_vs_global(
    t: Sequence[float],
    v: Sequence[float],
    dt: float = 1.0,
    method: str = "divided_diff",
    window: int = 4,
    max_global_nodes: int = 18,
) -> Dict[str, Any]:
    """Compare local windowed cubic vs. global polynomial interpolation (Runge's Phenomenon).

    For very long trips (> ``max_global_nodes`` points), the global polynomial is
    constructed on an evenly subsampled subset of ``max_global_nodes`` raw nodes
    so Runge oscillation is demonstrated clearly without IEEE-754 float overflow.
    """
    t_list, v_list = _validate_xy_nodes(t, v, min_points=4)
    windowed = resample_uniform(t_list, v_list, dt=dt, method=method, window=window)

    subsampled = False
    if len(t_list) > max_global_nodes:
        subsampled = True
        indices = [
            round(i * (len(t_list) - 1) / (max_global_nodes - 1))
            for i in range(max_global_nodes)
        ]
        # Deduplicate while preserving order
        seen = set()
        unique_idx = [idx for idx in indices if not (idx in seen or seen.add(idx))]
        t_global_nodes = [t_list[idx] for idx in unique_idx]
        v_global_nodes = [v_list[idx] for idx in unique_idx]
    else:
        t_global_nodes = t_list
        v_global_nodes = v_list

    t_grid = list(windowed.query_x)
    method_clean = method.strip().lower()
    if method_clean == "lagrange":
        global_res = lagrange_interpolate(t_global_nodes, v_global_nodes, t_grid, window=None)
    else:
        global_res = newton_divided_diff(t_global_nodes, v_global_nodes, t_grid, window=None)

    raw_min = min(v_list)
    raw_max = max(v_list)
    win_vals = list(windowed.value)
    glob_vals = list(global_res.value)

    finite_glob = [g for g in glob_vals if math.isfinite(g)]
    overflow_detected = len(finite_glob) != len(glob_vals)
    if overflow_detected:
        glob_overshoot = math.inf
        max_diff = math.inf
    else:
        glob_overshoot = max(0.0, max(glob_vals) - raw_max, raw_min - min(glob_vals))
        max_diff = max(abs(a - b) for a, b in zip(win_vals, glob_vals))
    win_overshoot = max(0.0, max(win_vals) - raw_max, raw_min - min(win_vals))

    return {
        "t_uniform": t_grid,
        "v_windowed": win_vals,
        "v_global": glob_vals,
        "window_size": window,
        "global_degree": len(t_global_nodes) - 1,
        "global_subsampled": subsampled,
        "global_overflow": overflow_detected,
        "windowed_max_overshoot": win_overshoot,
        "global_max_overshoot": glob_overshoot,
        "max_abs_difference": max_diff,
        "runge_detected": overflow_detected or glob_overshoot > max(5.0, 2.0 * win_overshoot),
    }
