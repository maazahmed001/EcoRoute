"""Pytest verification suite for Labs 4 & 5 (Root-Finding Solvers vs SymPy Benchmarks).

Verifies SRS FR-09.1 - FR-09.4, NFR-02, NFR-06, and Issues #30, #31, #32, #46:
- Bisection, False Position (Regula Falsi), Newton-Raphson (analytic & central-diff),
  and Fixed-Point Iteration match SymPy exact roots within 1e-6.
- Quadratic convergence of Newton-Raphson outperforms Bisection in iteration count.
- Continuous EV SoC(t) depletion (0%) and charging reserve (15%) benchmarker agrees
  across all 4 methods including repeating-cycle projection.
"""

from __future__ import annotations

import math

import pytest
import sympy as sp

from ecoroute_core.differentiation import differentiate_series
from ecoroute_core.interpolation import resample_uniform
from ecoroute_core.ode import benchmark_soc_ode_solvers
from ecoroute_core.roots import (
    benchmark_soc_root_finders,
    bisection,
    false_position,
    fixed_point,
    newton_raphson,
)
from physics.ev_model import compute_power_profile
from tests.conftest import sympy_exact_root


@pytest.mark.sympy
def test_labs4_5_all_four_root_finders_vs_sympy_cubic():
    """Lab 4/5 classic cubic f(x) = x^3 - x - 2 = 0 on [1, 2] (exact root ~= 1.5213797)."""
    x = sp.Symbol("x")
    expr = x**3 - x - 2
    exact = sympy_exact_root(expr, x, 1.5)

    f = lambda v: v**3 - v - 2.0
    df = lambda v: 3.0 * v**2 - 1.0
    g = lambda v: (v + 2.0) ** (1.0 / 3.0)  # |g'(1.5)| = 1/(3 * 3.5^(2/3)) ~= 0.144 < 1

    r_bis = bisection(f, 1.0, 2.0, tol=1e-7)
    r_fp = false_position(f, 1.0, 2.0, tol=1e-7)
    r_nr = newton_raphson(f, df=df, x0=1.5, tol=1e-7)
    r_nr_fd = newton_raphson(f, df=None, x0=1.5, tol=1e-7)
    r_fix = fixed_point(g, x0=1.5, tol=1e-7)

    for res in (r_bis, r_fp, r_nr, r_nr_fd, r_fix):
        assert res.converged is True
        assert abs(res.root - exact) < 1e-6
        assert len(res.history) == res.iterations

    # Quadratic Newton-Raphson must converge in far fewer iterations than Bisection
    assert r_nr.iterations < r_bis.iterations
    assert r_nr_fd.metadata["used_numerical_derivative"] is True


@pytest.mark.sympy
def test_labs4_5_transcendental_cos_minus_x_vs_sympy():
    """Lab 5 transcendental benchmark: cos(x) - x = 0 (Dottie number ~= 0.73908513)."""
    x = sp.Symbol("x")
    exact = sympy_exact_root(sp.cos(x) - x, x, 0.7)

    f = lambda v: math.cos(v) - v
    df = lambda v: -math.sin(v) - 1.0
    g = lambda v: math.cos(v)  # |g'(0.739)| = sin(0.739) ~= 0.673 < 1

    r_bis = bisection(f, 0.0, 1.0, tol=1e-7)
    r_fp = false_position(f, 0.0, 1.0, tol=1e-7)
    r_nr = newton_raphson(f, df=df, x0=0.5, tol=1e-7)
    r_fix = fixed_point(g, x0=0.5, tol=1e-7)

    for res in (r_bis, r_fp, r_nr, r_fix):
        assert res.converged is True
        assert abs(res.root - exact) < 1e-6


def test_lab4_5_ev_soc_depletion_and_15pct_reserve_benchmark(sample_highway_dataset, tesla_profile):
    """Run all 4 root-finders on real EV highway SoC(t) for 0% empty and 15% reserve."""
    resampled = resample_uniform(sample_highway_dataset.time_sec, sample_highway_dataset.speed_kmh, dt=1.0, clamp_non_negative=True)
    diff = differentiate_series(resampled.query_x, resampled.value, order=3, input_unit="kmh")
    power = compute_power_profile(tesla_profile, resampled.query_x, resampled.value, diff.values)
    ode_b = benchmark_soc_ode_solvers(power.t, power.p_batt_kw, tesla_profile.battery_capacity_kwh, initial_soc_pct=80.0, step_h=5.0)
    rk4 = ode_b["results"]["rk4"]

    # Linearly interpolate rk4 onto power.t for smooth continuous SoC(t)
    t_uni = power.t
    soc_uni = []
    for ti in t_uni:
        idx = min(int(ti // rk4.step_h), len(rk4.t) - 2)
        frac = (ti - rk4.t[idx]) / (rk4.t[idx + 1] - rk4.t[idx])
        soc_uni.append(rk4.y[idx] + frac * (rk4.y[idx + 1] - rk4.y[idx]))

    bench_0 = benchmark_soc_root_finders(t_uni, soc_uni, speed_kmh_series=power.speed_kmh, target_soc=0.0, tol=1e-5)
    bench_15 = benchmark_soc_root_finders(t_uni, soc_uni, speed_kmh_series=power.speed_kmh, target_soc=15.0, tol=1e-5)

    assert bench_0["ivt"].root_guaranteed is True
    assert bench_15["ivt"].root_guaranteed is True
    assert bench_0["model"]["projected"] is True  # 600s highway drive cycle needs multiple repeats to empty 80%

    # All 4 methods must converge and agree closely
    for bench in (bench_0, bench_15):
        for key, res in bench["results"].items():
            assert res.converged is True, f"{key} failed: {res.message}"
        assert bench["max_agreement_spread_sec"] < 0.5

    # 15% charging reserve MUST be reached strictly before 0% empty
    assert bench_15["consensus_time_sec"] < bench_0["consensus_time_sec"]
    assert bench_15["consensus_range_km"] < bench_0["consensus_range_km"]
    # Realistic highway range for 80% of 60 kWh Model 3 (~250-420 km)
    assert 200.0 < bench_0["consensus_range_km"] < 460.0
