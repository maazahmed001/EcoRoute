"""Pytest verification suite for Labs 9 & 10 (Numerical Integration).

Verifies SRS FR-07.1 - FR-07.3, NFR-03, NFR-09, and Issues #24, #25, #45:
- Trapezoidal Rule: exact on linear, O(h^2) error scaling on smooth functions.
- Simpson's 1/3 Rule: exact within 1e-10 on cubic polynomials, odd-n Trapezoidal tail fallback.
- Simpson's 3/8 Rule: exact within 1e-10 on cubic polynomials for ALL n >= 2
  (n % 3 == 0 pure 3/8, n % 3 == 1 and n % 3 == 2 high-order composite 3/8 + 1/3 fallback).
- Unequal-Segment Trapezoidal Rule directly on irregular timestamps.
- 4-method EV trip distance & energy comparison table.
"""

from __future__ import annotations

import math

import pytest
import sympy as sp

from ecoroute_core.integration import (
    compare_integration_methods,
    compute_trip_energy_metrics,
    simpson_one_third,
    simpson_three_eighth,
    trapezoidal,
    trapezoidal_unequal,
)


def _sympy_exact_integral(expr: sp.Expr, sym: sp.Symbol, a: float, b: float) -> float:
    return float(sp.integrate(expr, (sym, a, b)).evalf())


def test_lab9_10_cubic_exactness_simpson_1_3_and_3_8():
    """Verify NFR-03: Simpson's 1/3 (even n) and 3/8 (any n >= 2) are exact within 1e-10 on cubics."""
    x = sp.Symbol("x")
    poly = 2 * x**3 - 5 * x**2 + 3 * x + 7
    f = sp.lambdify(x, poly, "math")
    exact = _sympy_exact_integral(poly, x, 0.0, 6.0)

    # Simpson 1/3 on even n
    for n in [2, 4, 6, 12]:
        res = simpson_one_third(f, 0.0, 6.0, n)
        assert res.fallback_used is False
        assert abs(res.value - exact) < 1e-10

    # Simpson 3/8 on n % 3 == 0 (pure), n % 3 == 1 (fallback), n % 3 == 2 (fallback)
    for n in [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]:
        res = simpson_three_eighth(f, 0.0, 6.0, n)
        assert res.fallback_used is (n % 3 != 0)
        assert abs(res.value - exact) < 1e-10


def test_lab9_trapezoidal_oh2_convergence_vs_sympy():
    """Verify NFR-03: Trapezoidal error halves by ~4x (O(h^2)) when step size h is halved."""
    x = sp.Symbol("x")
    expr = sp.sin(x) + sp.exp(x / 3)
    f = sp.lambdify(x, expr, "math")
    exact = _sympy_exact_integral(expr, x, 0.0, math.pi)

    err_n20 = abs(trapezoidal(f, 0.0, math.pi, 20).value - exact)
    err_n40 = abs(trapezoidal(f, 0.0, math.pi, 40).value - exact)
    err_n80 = abs(trapezoidal(f, 0.0, math.pi, 80).value - exact)

    ratio_1 = err_n20 / err_n40
    ratio_2 = err_n40 / err_n80
    assert 3.9 < ratio_1 < 4.1
    assert 3.9 < ratio_2 < 4.1


def test_lab9_simpson_1_3_odd_interval_fallback():
    """Verify Simpson's 1/3 automatically applies a 1-segment Trapezoidal tail on odd n."""
    xs = [float(i) for i in range(6)]  # 5 intervals (odd)
    ys = [xi**2 for xi in xs]  # exact integral over [0, 5] = 125/3 = 41.66667

    res = simpson_one_third(xs, ys)
    assert res.fallback_used is True
    assert res.num_intervals == 5
    assert res.sub_rules == ["simpson_1_3 (4 intervals)", "trapezoidal (1 interval)"]
    # Exact on [0,4] = 64/3; trapezoidal on [4,5] = 0.5*(16+25) = 20.5 -> total = 41.83333...
    assert res.value == pytest.approx(64.0 / 3.0 + 20.5, abs=1e-12)


def test_lab10_simpson_3_8_handles_single_interval_and_arbitrary_n():
    """Verify Simpson 3/8 handles n=1..12 without crashing and records exact sub-rules."""
    f = lambda t: math.exp(-0.2 * t) * math.cos(t) + 2.0
    x_sym = sp.Symbol("x")
    exact = _sympy_exact_integral(sp.exp(-sp.Rational(1, 5) * x_sym) * sp.cos(x_sym) + 2, x_sym, 0.0, 4.0)

    r1 = simpson_three_eighth(f, 0.0, 4.0, 1)
    assert r1.fallback_used is True
    assert r1.sub_rules == ["trapezoidal (1 interval)"]

    r10 = simpson_three_eighth(f, 0.0, 4.0, 10)
    assert r10.fallback_used is True
    assert r10.sub_rules == ["simpson_3_8 (6 intervals)", "simpson_1_3 (4 intervals)"]
    assert abs(r10.value - exact) < 5e-4  # h = 0.4 -> O(h^4) truncation error ~= 2.5e-4

    r11 = simpson_three_eighth(f, 0.0, 4.0, 11)
    assert r11.fallback_used is True
    assert r11.sub_rules == ["simpson_3_8 (9 intervals)", "simpson_1_3 (2 intervals)"]
    assert abs(r11.value - exact) < 5e-4

    # Halving h shrinks mixed 3/8 + 1/3 error sharply (~12x) and pure 3/8 by ~16x (O(h^4))
    r20 = simpson_three_eighth(f, 0.0, 4.0, 20)
    assert abs(r20.value - exact) < 3e-5
    assert abs(r10.value - exact) / abs(r20.value - exact) > 10.0

    r12 = simpson_three_eighth(f, 0.0, 4.0, 12)
    r24 = simpson_three_eighth(f, 0.0, 4.0, 24)
    ratio_pure = abs(r12.value - exact) / abs(r24.value - exact)
    assert 15.0 < ratio_pure < 17.0


def test_lab10_trapezoidal_unequal_on_irregular_timestamps():
    """Verify Unequal-Segment Trapezoidal Rule is exact on piecewise-linear irregular logs."""
    t_raw = [0.0, 3.0, 10.0, 12.0, 20.0, 27.0]
    # Linear function y = 2*t + 5 -> exact integral on [0, 27] = [t^2 + 5t]_0^27 = 729 + 135 = 864
    y_raw = [2.0 * ti + 5.0 for ti in t_raw]

    res = trapezoidal_unequal(t_raw, y_raw)
    assert res.method == "trapezoidal_unequal"
    assert res.step_h is None
    assert res.num_intervals == 5
    assert res.value == pytest.approx(864.0, abs=1e-12)
    assert res.metadata["min_segment"] == pytest.approx(2.0)
    assert res.metadata["max_segment"] == pytest.approx(8.0)


def test_ev_trip_energy_metrics_and_four_method_comparison():
    """Verify EV distance (km), gross/regen/net energy (kWh), Wh/km, and 4-method comparison."""
    # 10-second constant 72 km/h trip at 14.4 kW constant battery draw:
    # Distance = 72 * 10 / 3600 = 0.2 km; Net Energy = 14.4 * 10 / 3600 = 0.04 kWh; Wh/km = 200.0
    t_uni = [float(i) for i in range(11)]  # 10 intervals (even, not mult of 3)
    v_uni = [72.0] * 11
    p_batt = [14.4] * 11
    p_regen = [0.0] * 11

    metrics = compute_trip_energy_metrics(t_uni, v_uni, p_batt, method="simpson_1_3", p_regen_kw=p_regen)
    assert metrics["distance_km"] == pytest.approx(0.2, abs=1e-12)
    assert metrics["net_energy_kwh"] == pytest.approx(0.04, abs=1e-12)
    assert metrics["gross_energy_kwh"] == pytest.approx(0.04, abs=1e-12)
    assert metrics["regen_energy_kwh"] == pytest.approx(0.0, abs=1e-12)
    assert metrics["wh_per_km"] == pytest.approx(200.0, abs=1e-10)

    t_raw = [0.0, 2.0, 7.0, 10.0]
    v_raw = [72.0, 72.0, 72.0, 72.0]
    table = compare_integration_methods(t_uni, v_uni, p_batt, t_raw=t_raw, speed_raw_kmh=v_raw, p_regen_uniform_kw=p_regen)
    assert len(table) == 4
    for row in table:
        assert row["distance_km"] == pytest.approx(0.2, abs=1e-12)
    # Simpson 3/8 had 10 intervals -> fallback_used True
    assert table[2]["fallback_used"] is True


def test_integration_edge_case_validation():
    """Verify non-monotonic x, non-uniform grids, and <2 points raise ValueError."""
    with pytest.raises(ValueError):
        trapezoidal([0.0], [1.0])
    with pytest.raises(ValueError):
        trapezoidal([0.0, 2.0, 1.5, 3.0], [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError):
        simpson_one_third([0.0, 1.0, 3.0, 4.0], [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError):
        trapezoidal_unequal([0.0, 2.0, 2.0, 5.0], [1.0, 2.0, 3.0, 4.0])
