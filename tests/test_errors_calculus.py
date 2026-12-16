"""Pytest verification suite for Labs 2 & 3 (Error Analysis & Calculus Theorems).

Verifies SRS FR-12.1 - FR-12.3, Issues #38, #39, #46:
- Lab 2: Absolute/relative error, add/sub/mul/div/power/cuboid propagation,
  EV sensor tolerance -> Range +/- Delta_Range confidence bounds, integer-arithmetic
  custom_integer_sqrt vs math.sqrt rounding error, and Taylor series truncation decay.
- Lab 3: EVT (symbolic SymPy & discrete EV trip power/speed), IVT (sign-change
  root guarantee & endpoint check), and MVT (symbolic secant=tangent & discrete EV
  trip instantaneous vs average acceleration).
"""

from __future__ import annotations

import math

import pytest
import sympy as sp

from ecoroute_core.calculus import (
    discrete_trip_evt,
    discrete_trip_mvt,
    extreme_value_theorem,
    intermediate_value_theorem,
    mean_value_theorem,
)
from ecoroute_core.errors import (
    absolute_error,
    compare_sqrt_rounding_error,
    custom_integer_sqrt,
    propagate_add_sub,
    propagate_cuboid,
    propagate_ev_range_uncertainty,
    propagate_mul_div,
    propagate_power,
    relative_error,
    relative_error_pct,
    taylor_truncation_study,
)
from tests.conftest import sympy_exact_extrema


# ======================================================================
# Lab 2: Error Metrics & Uncertainty Propagation
# ======================================================================


def test_lab2_absolute_and_relative_error():
    assert absolute_error(math.pi, 3.14159) == pytest.approx(abs(math.pi - 3.14159), abs=1e-12)
    assert relative_error(100.0, 98.5) == pytest.approx(0.015, abs=1e-12)
    assert relative_error_pct(100.0, 98.5) == pytest.approx(1.5, abs=1e-12)

    with pytest.raises(ValueError, match="true_val == 0"):
        relative_error(0.0, 0.1)


def test_lab2_uncertainty_propagation_rules_and_cuboid():
    # Add/Sub: Delta_R = sqrt(0.3^2 + 0.4^2) = 0.5
    add_res = propagate_add_sub(10.0, 0.3, 5.0, 0.4, "add")
    assert add_res.value == pytest.approx(15.0)
    assert add_res.uncertainty == pytest.approx(0.5, abs=1e-12)
    assert add_res.lower_bound == pytest.approx(14.5)
    assert add_res.upper_bound == pytest.approx(15.5)

    sub_res = propagate_add_sub(10.0, 0.3, 5.0, 0.4, "sub")
    assert sub_res.value == pytest.approx(5.0)
    assert sub_res.uncertainty == pytest.approx(0.5, abs=1e-12)

    # Mul/Div: R = 20 * 5 = 100, dR = 100 * sqrt((0.2/20)^2 + (0.1/5)^2) = 100 * sqrt(0.01^2 + 0.02^2)
    mul_res = propagate_mul_div(20.0, 0.2, 5.0, 0.1, "mul")
    expected_mul_d = 100.0 * math.hypot(0.01, 0.02)
    assert mul_res.value == pytest.approx(100.0)
    assert mul_res.uncertainty == pytest.approx(expected_mul_d, abs=1e-12)

    div_res = propagate_mul_div(20.0, 0.2, 5.0, 0.1, "div")
    assert div_res.value == pytest.approx(4.0)
    assert div_res.uncertainty == pytest.approx(4.0 * math.hypot(0.01, 0.02), abs=1e-12)

    # Power rule: R = 5^3 = 125, dR = 125 * 3 * (0.1 / 5) = 7.5
    pow_res = propagate_power(5.0, 0.1, 3.0)
    assert pow_res.value == pytest.approx(125.0)
    assert pow_res.uncertainty == pytest.approx(7.5, abs=1e-12)

    # Lab 2 Cuboid benchmark: L=10±0.1, W=5±0.05, H=4±0.04 -> V=200, rel=sqrt(3)*0.01
    cuboid = propagate_cuboid(10.0, 0.1, 5.0, 0.05, 4.0, 0.04)
    assert cuboid["volume"].value == pytest.approx(200.0)
    assert cuboid["volume"].uncertainty == pytest.approx(200.0 * math.sqrt(3) * 0.01, abs=1e-10)
    assert cuboid["surface_area"].value == pytest.approx(220.0)
    assert cuboid["surface_area"].uncertainty > 0.0


def test_lab2_ev_range_sensor_uncertainty_propagation():
    res = propagate_ev_range_uncertainty(
        distance_km=15.0,
        net_energy_kwh=2.5,
        battery_capacity_kwh=60.0,
        mean_speed_kmh=50.0,
        pack_voltage_v=350.0,
        dv_kmh=1.0,    # 2%
        dV_volt=3.5,   # 1%
        dE_kwh=0.6,    # 1%
        initial_soc_pct=100.0,
    )
    # Nominal range = 60 * (15 / 2.5) = 360 km
    expected_rel = math.sqrt(0.02**2 + 0.01**2 + 0.01**2)
    assert res.nominal_range_km == pytest.approx(360.0, abs=1e-10)
    assert res.relative_uncertainty_pct == pytest.approx(100.0 * expected_rel, abs=1e-10)
    assert res.delta_range_km == pytest.approx(360.0 * expected_rel, abs=1e-10)
    assert res.range_low_km == pytest.approx(360.0 - res.delta_range_km, abs=1e-10)
    assert res.range_high_km == pytest.approx(360.0 + res.delta_range_km, abs=1e-10)
    # Variance shares sum cleanly to 100% and speed dominates (4 / 6 = 66.67%)
    total_share = res.speed_variance_share_pct + res.voltage_variance_share_pct + res.capacity_variance_share_pct
    assert total_share == pytest.approx(100.0, abs=1e-10)
    assert res.speed_variance_share_pct == pytest.approx(400.0 / 6.0, abs=1e-8)


def test_lab2_integer_sqrt_rounding_and_taylor_truncation():
    # Scaled integer sqrt accuracy scales cleanly with precision_digits
    err_2 = abs(custom_integer_sqrt(2.0, precision_digits=2) - math.sqrt(2.0))
    err_5 = abs(custom_integer_sqrt(2.0, precision_digits=5) - math.sqrt(2.0))
    assert err_2 < 1e-2
    assert err_5 < 1e-5
    assert err_5 < err_2 / 100.0
    assert custom_integer_sqrt(9.0, precision_digits=6) == pytest.approx(3.0, abs=1e-12)

    rows = compare_sqrt_rounding_error([2.0, 5.0, 10.0], precision_digits=4)
    assert len(rows) == 3
    assert all(r["abs_error"] <= 1e-4 for r in rows)

    # Taylor truncation: Machin converges to machine precision quickly; exp(1) converges < 1e-12 by N=18
    leibniz = taylor_truncation_study("pi_arctan", max_terms=40)
    machin = taylor_truncation_study("pi_machin", max_terms=12)
    exp_study = taylor_truncation_study("exp", x=1.0, max_terms=18)
    assert leibniz["final_abs_error"] < 0.03
    assert machin["final_abs_error"] < 1e-14
    assert exp_study["final_abs_error"] < 1e-12
    assert exp_study["rows"][-1]["abs_error"] < exp_study["rows"][0]["abs_error"]


# ======================================================================
# Lab 3: EVT, IVT & MVT Verifiers vs SymPy Exact Benchmarks
# ======================================================================


@pytest.mark.sympy
def test_lab3_evt_symbolic_matches_sympy():
    # f(x) = x^3 - 6x^2 + 9x + 2 on [0, 4]: f'(x) = 3(x-1)(x-3) -> local max at x=1 (y=6), min at x=3 (y=2)
    # Endpoints: f(0)=2, f(4)=6 -> global min=2, global max=6
    x = sp.Symbol("x", real=True)
    expr = x**3 - 6 * x**2 + 9 * x + 2
    exact = sympy_exact_extrema(expr, x, 0.0, 4.0)

    res = extreme_value_theorem(expr, 0.0, 4.0, var="x")
    assert res.min_value == pytest.approx(exact["min"][1], abs=1e-10)
    assert res.max_value == pytest.approx(exact["max"][1], abs=1e-10)
    assert len(res.critical_points) == 2

    # Asymmetric interval [0, 5] where endpoint f(5) = 22 is unique global max
    res2 = extreme_value_theorem("x**3 - 6*x**2 + 9*x + 2", 0.0, 5.0)
    assert res2.max_x == pytest.approx(5.0, abs=1e-10)
    assert res2.max_value == pytest.approx(22.0, abs=1e-10)


def test_lab3_discrete_trip_evt():
    t = [0.0, 1.0, 2.0, 3.0, 4.0]
    p = [1.2, 42.5, 18.0, -19.4, 2.0]
    evt = discrete_trip_evt(t, p, label="Net Power (kW)")
    assert evt["max_value"] == pytest.approx(42.5)
    assert evt["max_time_sec"] == pytest.approx(1.0)
    assert evt["min_value"] == pytest.approx(-19.4)
    assert evt["min_time_sec"] == pytest.approx(3.0)


def test_lab3_ivt_verification_and_edge_cases():
    # Strict sign change: x^2 - 2 on [1, 2]
    ok = intermediate_value_theorem(lambda x: x * x - 2.0, 1.0, 2.0, target=0.0)
    assert ok.root_guaranteed is True
    assert ok.exact_endpoint_root is None

    # Same sign (no IVT guarantee): x^2 + 1 on [0, 3]
    fail = intermediate_value_theorem(lambda x: x * x + 1.0, 0.0, 3.0, target=0.0)
    assert fail.root_guaranteed is False

    # Exact endpoint root: SoC(t) = 100 - 2*t hitting target=20 at t=40
    edge = intermediate_value_theorem(lambda t: 100.0 - 2.0 * t, 0.0, 40.0, target=20.0)
    assert edge.root_guaranteed is True
    assert edge.exact_endpoint_root == pytest.approx(40.0)


@pytest.mark.sympy
def test_lab3_mvt_symbolic_and_discrete_ev_trip():
    # f(x) = x^3 - 3x on [0, 2]: secant slope = (2 - 0) / 2 = 1 -> 3c^2 - 3 = 1 -> c = sqrt(4/3)
    res = mean_value_theorem("x**3 - 3*x", 0.0, 2.0)
    assert res.secant_slope == pytest.approx(1.0, abs=1e-10)
    assert len(res.c_points) == 1
    assert res.c_points[0] == pytest.approx(math.sqrt(4.0 / 3.0), abs=1e-9)

    # Discrete trip MVT: v(t) = 3.6 * (0.25 * t^2) km/h -> v_ms(t) = 0.25*t^2 -> a(t) = 0.5*t
    # On [0, 10], v_ms(0)=0, v_ms(10)=25 -> avg_accel = 2.5 m/s^2 -> a(c) = 2.5 at c = 5.0 s!
    ts = [float(i) for i in range(11)]
    v_kmh = [3.6 * 0.25 * (ti**2) for ti in ts]
    a_ms2 = [0.5 * ti for ti in ts]
    mvt_trip = discrete_trip_mvt(ts, v_kmh, a_ms2)
    assert mvt_trip["avg_accel_ms2"] == pytest.approx(2.5, abs=1e-10)
    assert mvt_trip["primary_c_sec"] == pytest.approx(5.0, abs=1e-10)
    assert mvt_trip["verified"] is True
