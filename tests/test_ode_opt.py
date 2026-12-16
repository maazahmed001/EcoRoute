"""Pytest verification suite for Labs 11, 12 & 13 (ODE Solvers & Golden Section Search).

Verifies SRS FR-08, FR-10, NFR-02, NFR-04, and Issue #46:
- Exact convergence orders O(h) Euler, O(h^2) Improved Euler & RK2, O(h^3) RK3,
  O(h^4) RK4 benchmarked against SymPy analytical IVP solution y' = -2y + x^3 * e^{-2x}.
- Strict accuracy hierarchy: err(RK4) << err(RK3) << err(RK2) << err(Euler).
- Golden Section Search (min & max) matches SymPy exact optimum of EV steady-state
  Wh/km within 1e-5 across all built-in EV presets, plus AC load sensitivity shift.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest
import sympy as sp

from ecoroute_core.ode import (
    benchmark_soc_ode_solvers,
    euler,
    improved_euler,
    rk2,
    rk3,
    rk4,
)
from ecoroute_core.optimization import (
    golden_section_max,
    golden_section_min,
    optimize_eco_cruising_speed,
    sensitivity_sweep_eco_speed,
)
from physics.ev_model import (
    AIR_DENSITY_KG_M3,
    EV_PRESETS,
    GRAVITY_M_S2,
    TESLA_MODEL_3_RWD,
    RuntimeModifiers,
    steady_state_range_km,
    steady_state_wh_per_km,
)
from tests.conftest import sympy_exact_extrema, sympy_exact_ode_solution


# ======================================================================
# Labs 11-12: ODE Convergence Orders vs SymPy Analytical IVP (NFR-04)
# ======================================================================


@pytest.mark.sympy
def test_labs11_12_ode_convergence_orders_vs_sympy():
    """SRS Section 9 IVP: y' = -2y + x^3 * exp(-2x), y(0) = 1 over [0, 2]."""
    x_sym = sp.Symbol("x")
    y_fn = sp.Function("y")
    rhs = -2 * y_fn(x_sym) + x_sym**3 * sp.exp(-2 * x_sym)
    exact_expr = sympy_exact_ode_solution(rhs, x_sym, y_fn, x0=0.0, y0=1.0)
    y_exact = sp.lambdify(x_sym, exact_expr, "math")
    exact_end = float(y_exact(2.0))

    f = lambda t, y: -2.0 * y + (t**3) * math.exp(-2.0 * t)

    h1, h2 = 0.1, 0.05  # halving step size h -> error ratios should match 2^p

    err_e1 = abs(euler(f, 0.0, 1.0, 2.0, h1).y[-1] - exact_end)
    err_e2 = abs(euler(f, 0.0, 1.0, 2.0, h2).y[-1] - exact_end)
    assert 1.8 < (err_e1 / err_e2) < 2.3  # O(h)

    err_heun1 = abs(improved_euler(f, 0.0, 1.0, 2.0, h1).y[-1] - exact_end)
    err_heun2 = abs(improved_euler(f, 0.0, 1.0, 2.0, h2).y[-1] - exact_end)
    assert 3.6 < (err_heun1 / err_heun2) < 4.5  # O(h^2)

    err_rk2_1 = abs(rk2(f, 0.0, 1.0, 2.0, h1).y[-1] - exact_end)
    err_rk2_2 = abs(rk2(f, 0.0, 1.0, 2.0, h2).y[-1] - exact_end)
    assert 3.6 < (err_rk2_1 / err_rk2_2) < 4.5  # O(h^2)

    err_rk3_1 = abs(rk3(f, 0.0, 1.0, 2.0, h1).y[-1] - exact_end)
    err_rk3_2 = abs(rk3(f, 0.0, 1.0, 2.0, h2).y[-1] - exact_end)
    assert 7.0 < (err_rk3_1 / err_rk3_2) < 9.2  # O(h^3)

    err_rk4_1 = abs(rk4(f, 0.0, 1.0, 2.0, h1).y[-1] - exact_end)
    err_rk4_2 = abs(rk4(f, 0.0, 1.0, 2.0, h2).y[-1] - exact_end)
    assert 14.0 < (err_rk4_1 / err_rk4_2) < 18.0  # O(h^4)

    # Strict accuracy ordering at h = 0.05
    assert err_rk4_2 < err_rk3_2 < err_rk2_2 < err_e2
    assert err_rk4_2 < 1e-6


def test_labs11_12_integer_step_guard_no_overshoot():
    """Verify SRS Section 2.4 integer step loop ends at exact t_end without float overshoot."""
    res = rk4(lambda t, y: -0.01 * y, 0.0, 100.0, 10.0, 0.1)
    assert res.num_steps == 100
    assert len(res.t) == 101
    assert res.t[-1] == pytest.approx(10.0, abs=1e-12)


def test_labs11_12_battery_soc_ode_benchmark_exact_constant_draw():
    """Constant 12 kW draw for 3600s on a 60 kWh battery drains exactly 20% SoC."""
    t_grid = [float(i * 60) for i in range(61)]  # 0..3600 s
    p_kw = [12.0] * len(t_grid)
    bench = benchmark_soc_ode_solvers(t_grid, p_kw, battery_capacity_kwh=60.0, initial_soc_pct=100.0, step_h=60.0)
    for key, res in bench["results"].items():
        assert res.y[-1] == pytest.approx(80.0, abs=1e-10), f"{key} mismatch"


# ======================================================================
# Lab 13: Golden Section Search vs SymPy Analytical Optimum (NFR-02)
# ======================================================================


@pytest.mark.sympy
def test_lab13_golden_section_min_and_max_vs_sympy():
    """Verify golden_section_min and golden_section_max match SymPy exact extrema within 1e-6."""
    x = sp.Symbol("x", real=True)
    expr = (x - 3.7) ** 2 + 5.0
    f = sp.lambdify(x, expr, "math")
    exact = sympy_exact_extrema(expr, x, 0.0, 10.0)

    r_min = golden_section_min(f, 0.0, 10.0, tol=1e-7)
    assert r_min.converged is True
    assert abs(r_min.x_opt - exact["min"][0]) < 1e-6
    assert abs(r_min.f_opt - exact["min"][1]) < 1e-10

    r_max = golden_section_max(lambda v: -f(v), 0.0, 10.0, tol=1e-7)
    assert r_max.converged is True
    assert abs(r_max.x_opt - exact["min"][0]) < 1e-6


@pytest.mark.sympy
def test_lab13_ev_eco_speed_optimizer_matches_sympy_for_all_presets():
    """Verify Golden Section optimal cruising speed matches SymPy d(Wh/km)/dv = 0 within 1e-4 km/h."""
    v = sp.Symbol("v", positive=True)
    for profile in EV_PRESETS.values():
        v_ms = v / sp.Rational(36, 10)
        f_aero = sp.Rational(1, 2) * AIR_DENSITY_KG_M3 * profile.drag_coeff * profile.frontal_area_m2 * v_ms**2
        f_roll = profile.rolling_resistance * profile.mass_kg * GRAVITY_M_S2
        p_batt_kw = ((f_aero + f_roll) * v_ms / 1000.0) / profile.drive_efficiency + profile.ac_power_kw
        e_wh_km = (p_batt_kw * 1000.0) / v
        exact = sympy_exact_extrema(e_wh_km, v, 15.0, 160.0)

        opt = optimize_eco_cruising_speed(
            wh_per_km_fn=lambda spd, p=profile: steady_state_wh_per_km(p, spd),
            range_km_fn=lambda spd, p=profile: steady_state_range_km(p, spd),
            v_min_kmh=15.0,
            v_max_kmh=160.0,
            tol=1e-6,
        )
        assert abs(opt["optimal_speed_kmh"] - exact["min"][0]) < 1e-4
        assert abs(opt["min_wh_per_km"] - exact["min"][1]) < 1e-6
        assert opt["speed_agreement_kmh"] < 1e-4


def test_lab13_sensitivity_sweep_ac_load_increases_optimal_speed():
    """Higher constant AC load shifts optimal eco-cruising speed upward to minimize Wh/km."""
    sweep = sensitivity_sweep_eco_speed(
        evaluator=lambda v, ac: steady_state_wh_per_km(TESLA_MODEL_3_RWD, v, modifiers=RuntimeModifiers(ac_power_kw=ac)),
        param_values=[0.5, 1.5, 3.0],
        battery_capacity_kwh=TESLA_MODEL_3_RWD.battery_capacity_kwh,
    )
    assert sweep[0]["optimal_speed_kmh"] < sweep[1]["optimal_speed_kmh"] < sweep[2]["optimal_speed_kmh"]
    assert sweep[0]["max_range_km"] > sweep[1]["max_range_km"] > sweep[2]["max_range_km"]
