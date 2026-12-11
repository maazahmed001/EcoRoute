"""Pytest verification suite for Labs 6, 7 & 8 (Interpolation & Differentiation).

Verifies SRS FR-03, FR-04, FR-05, NFR-09, and Issues #19, #20, #21, #22, #45:
- Lab 6: Newton's Forward & Backward Interpolation + difference tables + uniform grid guard.
- Lab 7: Newton's Divided Difference & Lagrange (windowed cubic & global), Runge's
  phenomenon comparison, distinct-node guard, and uniform resampling.
- Lab 8: Corrected Newton Forward & Backward Differentiation vs. exact SymPy derivatives,
  full series boundary switching, and hard-accel / regen event flagging.
"""

from __future__ import annotations

import math

import pytest
import sympy as sp

from ecoroute_core.differentiation import (
    detect_acceleration_events,
    differentiate_series,
    newton_backward_diff,
    newton_forward_diff,
)
from ecoroute_core.interpolation import (
    backward_difference_table,
    compare_windowed_vs_global,
    divided_difference_table,
    forward_difference_table,
    lagrange_interpolate,
    newton_backward,
    newton_divided_diff,
    newton_forward,
    resample_uniform,
)


# ======================================================================
# Lab 6: Newton's Forward & Backward Interpolation
# ======================================================================


def test_lab6_newton_forward_tan_012():
    """Verify Lab 6 Task 1: tan(0.12) ~= 0.120528 from uniform table."""
    x = [0.10, 0.15, 0.20, 0.25, 0.30]
    y = [0.1003, 0.1511, 0.2027, 0.2553, 0.3093]

    res = newton_forward(x, y, 0.12)
    assert res.method == "newton_forward"
    assert res.step_h == pytest.approx(0.05, abs=1e-12)
    assert res.u_param == pytest.approx(0.4, abs=1e-12)
    assert res.value == pytest.approx(0.12052848, abs=1e-6)
    assert res.difference_table is not None
    assert res.difference_table[0][1] == pytest.approx(0.0508, abs=1e-10)
    assert res.difference_table[0][2] == pytest.approx(0.0008, abs=1e-10)


def test_lab6_newton_backward_matches_exact_polynomial_and_forward():
    """Verify Newton Backward matches Newton Forward and exact cubic polynomial."""
    # Exact cubic p(x) = 0.0001*x^3 - 0.03*x^2 + 5.8266666667*x - 600 -> p(300) = 1148.0
    x_sym = sp.Symbol("x")
    poly = sp.Rational(1, 10000) * x_sym**3 - sp.Rational(3, 100) * x_sym**2 + sp.Rational(1748, 300) * x_sym - 600
    f = sp.lambdify(x_sym, poly, "math")

    x = [100.0, 150.0, 200.0, 250.0, 350.0]  # non-uniform check below; use uniform here:
    x_uni = [100.0, 150.0, 200.0, 250.0, 300.0, 350.0]
    y_uni = [f(xi) for xi in x_uni]

    bwd_exact = newton_backward(x_uni, y_uni, 300.0)
    assert bwd_exact.value == pytest.approx(1148.0, abs=1e-9)

    # Query near end (x = 325) with both forward & backward — identical polynomial!
    q = 325.0
    fwd = newton_forward(x_uni, y_uni, q)
    bwd = newton_backward(x_uni, y_uni, q)
    assert fwd.value == pytest.approx(f(q), abs=1e-10)
    assert bwd.value == pytest.approx(f(q), abs=1e-10)
    assert fwd.value == pytest.approx(bwd.value, abs=1e-10)

    # Check non-uniform grid raises clean ValueError
    with pytest.raises(ValueError, match="not uniformly spaced"):
        newton_forward(x, [f(xi) for xi in x], 225.0)
    with pytest.raises(ValueError, match="not uniformly spaced"):
        newton_backward(x, [f(xi) for xi in x], 300.0)


def test_lab6_difference_tables_structure():
    """Verify forward & backward difference tables have exact values and triangular None mask."""
    y = [1.0, 8.0, 27.0, 64.0]  # x^3 for x = 1, 2, 3, 4
    ft = forward_difference_table(y)
    bt = backward_difference_table(y)
    # 3rd forward & backward differences of x^3 with h=1 equal 3! = 6
    assert ft[0][3] == pytest.approx(6.0, abs=1e-12)
    assert ft[1][3] is None
    assert bt[3][3] == pytest.approx(6.0, abs=1e-12)
    assert bt[0][1] is None


# ======================================================================
# Lab 7: Newton's Divided Difference & Lagrange Interpolation
# ======================================================================


def test_lab7_divided_difference_manual_log10_301():
    """Verify Lab 7 manual task: log10(301) ~= 2.4786 from uneven nodes [300, 304, 305, 307]."""
    x = [300.0, 304.0, 305.0, 307.0]
    y = [2.4771, 2.4829, 2.4843, 2.4871]

    res = newton_divided_diff(x, y, 301.0, window=4)
    assert res.value == pytest.approx(2.478596, abs=1e-4)
    assert res.difference_table is not None
    assert res.difference_table[0][1] == pytest.approx((2.4829 - 2.4771) / 4.0, abs=1e-12)


def test_lab7_lagrange_manual_and_divided_diff_agreement():
    """Verify Lab 7 Lagrange Task 3 and <1e-9 agreement with global Divided Difference."""
    x = [5.0, 6.0, 9.0, 11.0]
    y = [12.0, 13.0, 14.0, 16.0]

    lag = lagrange_interpolate(x, y, 10.0, window=None)
    dd = newton_divided_diff(x, y, 10.0, window=None)

    assert lag.value == pytest.approx(44.0 / 3.0, abs=1e-10)
    assert dd.value == pytest.approx(44.0 / 3.0, abs=1e-10)
    assert abs(lag.value - dd.value) < 1e-12
    assert lag.basis_weights is not None
    # Partition of unity: sum of Lagrange basis weights L_i(x_q) == 1
    assert sum(lag.basis_weights) == pytest.approx(1.0, abs=1e-12)


def test_lab7_exact_cubic_reproduction_windowed_and_global():
    """Verify degree <= 3 polynomials are reproduced within 1e-10 on uneven grids."""
    t_sym = sp.Symbol("t")
    poly = 0.002 * t_sym**3 - 0.15 * t_sym**2 + 4.5 * t_sym + 12.0
    f = sp.lambdify(t_sym, poly, "math")

    t_uneven = [0.0, 2.0, 5.0, 9.0, 14.0, 20.0, 27.0, 35.0, 40.0, 48.0]
    v_uneven = [f(ti) for ti in t_uneven]

    for q in [1.0, 7.5, 16.2, 25.0, 38.4, 46.0]:
        exact = f(q)
        dd_win = newton_divided_diff(t_uneven, v_uneven, q, window=4)
        lag_win = lagrange_interpolate(t_uneven, v_uneven, q, window=4)
        dd_glob = newton_divided_diff(t_uneven, v_uneven, q, window=None)
        lag_glob = lagrange_interpolate(t_uneven, v_uneven, q, window=None)

        assert abs(dd_win.value - exact) < 1e-10
        assert abs(lag_win.value - exact) < 1e-10
        assert abs(dd_glob.value - exact) < 1e-9
        assert abs(lag_glob.value - exact) < 1e-9


def test_lab7_duplicate_nodes_rejected():
    """Verify zero-denominator guard when duplicate x-nodes are passed."""
    with pytest.raises(ValueError, match="Duplicate"):
        divided_difference_table([0.0, 2.0, 2.0, 5.0], [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError, match="Duplicate"):
        lagrange_interpolate([0.0, 2.0, 2.0, 5.0], [1.0, 2.0, 3.0, 4.0], 1.5)


@pytest.mark.parametrize("dt", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("method", ["divided_diff", "lagrange"])
def test_lab7_resample_uniform_steps(dt: float, method: str):
    """Verify uniform resampling supports dt in {0.5, 1.0, 2.0}s with both methods."""
    t_raw = [0.0, 3.0, 7.0, 12.0, 15.0, 20.0]
    v_raw = [0.0, 22.0, 45.0, 50.0, 30.0, 0.0]
    res = resample_uniform(t_raw, v_raw, dt=dt, method=method, window=4)

    t_uni = res.query_x
    v_uni = res.value
    assert len(t_uni) == len(v_uni) == int(round(20.0 / dt)) + 1
    assert t_uni[0] == pytest.approx(0.0)
    assert t_uni[-1] == pytest.approx(20.0)
    for i in range(len(t_uni) - 1):
        assert (t_uni[i + 1] - t_uni[i]) == pytest.approx(dt, abs=1e-10)
    # Exact interpolation at raw node endpoints
    assert v_uni[0] == pytest.approx(0.0, abs=1e-10)
    assert v_uni[-1] == pytest.approx(0.0, abs=1e-10)


def test_lab7_runge_phenomenon_guard_demonstrated():
    """Verify global high-degree polynomial exhibits Runge oscillation while windowed stays bounded."""
    # Classic Runge function f(x) = 1 / (1 + 25*x^2) scaled to EV speed range on 15 nodes
    n = 15
    xs = [-1.0 + 2.0 * i / (n - 1) for i in range(n)]
    ys = [100.0 / (1.0 + 25.0 * xi * xi) for xi in xs]

    comp = compare_windowed_vs_global(xs, ys, dt=0.05, method="divided_diff", window=4)
    assert comp["runge_detected"] is True
    assert comp["global_max_overshoot"] > 50.0
    assert comp["windowed_max_overshoot"] < comp["global_max_overshoot"]


# ======================================================================
# Lab 8: Corrected Newton Forward & Backward Differentiation
# ======================================================================


def test_lab8_exact_cubic_derivative_vs_sympy():
    """Verify corrected Lab 8 Forward/Backward derivatives match SymPy within 1e-10 on cubics."""
    t_sym = sp.Symbol("t")
    expr = 0.05 * t_sym**3 - 0.8 * t_sym**2 + 3.2 * t_sym + 10.0
    dexpr = sp.diff(expr, t_sym)
    f = sp.lambdify(t_sym, expr, "math")
    df = sp.lambdify(t_sym, dexpr, "math")

    t = [float(i) for i in range(0, 21)]  # h = 1.0
    y = [f(ti) for ti in t]

    # Single-point forward & backward checks
    assert newton_forward_diff(t, y, index=0, order=3) == pytest.approx(df(0.0), abs=1e-10)
    assert newton_forward_diff(t, y, index=5, order=3) == pytest.approx(df(5.0), abs=1e-10)
    assert newton_backward_diff(t, y, index=-1, order=3) == pytest.approx(df(20.0), abs=1e-10)
    assert newton_backward_diff(t, y, index=18, order=3) == pytest.approx(df(18.0), abs=1e-10)

    # Full series with seamless forward -> backward switching
    res = differentiate_series(t, y, order=3, input_unit="ms")
    assert len(res.values) == len(t)
    assert res.methods_used[0] == "forward"
    assert res.methods_used[-1] == "backward"
    for ti, num_d in zip(t, res.values):
        assert abs(num_d - df(ti)) < 1e-10


def test_lab8_constant_speed_zero_derivative_and_event_flags():
    """Verify constant speed produces a(t) == 0 and synthetic ramp triggers hard-accel & regen flags."""
    t_const = [float(i) for i in range(10)]
    v_const = [60.0] * 10
    res_const = differentiate_series(t_const, v_const, order=3, input_unit="kmh")
    assert all(abs(a) < 1e-12 for a in res_const.values)
    assert res_const.hard_accel_indices == []
    assert res_const.regen_brake_indices == []

    # Linear accel (+3.0 m/s^2 -> +10.8 km/h/s) then linear braking (-2.0 m/s^2 -> -7.2 km/h/s)
    t = [float(i) for i in range(12)]
    v_accel = [10.8 * i for i in range(6)]
    v_brake = [v_accel[-1] - 7.2 * (i + 1) for i in range(6)]
    res_ev = differentiate_series(t, v_accel + v_brake, order=1, input_unit="kmh")
    assert len(res_ev.hard_accel_indices) >= 4
    assert len(res_ev.regen_brake_indices) >= 4

    events = detect_acceleration_events(res_ev.t, res_ev.values)
    assert len(events["hard_acceleration"]) == len(res_ev.hard_accel_indices)
    assert len(events["regenerative_braking"]) == len(res_ev.regen_brake_indices)


def test_lab8_invalid_order_and_bounds():
    """Verify out-of-range order/index raises clear ValueError / IndexError."""
    t = [0.0, 1.0, 2.0, 3.0]
    y = [0.0, 1.0, 4.0, 9.0]
    with pytest.raises(ValueError):
        newton_forward_diff(t, y, index=2, order=3)
    with pytest.raises(ValueError):
        newton_backward_diff(t, y, index=1, order=3)
    with pytest.raises(IndexError):
        newton_forward_diff(t, y, index=10, order=1)
