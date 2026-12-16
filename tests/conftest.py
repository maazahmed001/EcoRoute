"""Shared Pytest fixtures and SymPy ground-truth verification helpers (Ticket #18).

Provides:
- Temp SQLite DB fixture (`temp_db`) with 3 built-in presets seeded.
- Sample EV profile & bundled CSV fixtures.
- Synthetic analytical drive cycles (cubic speed, constant speed, short non-depleting).
- SymPy exact-solution helpers for roots, derivatives, definite integrals, IVPs, and extrema.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import pytest
import sympy as sp

from database.db import EcoRouteDB, init_db
from physics.ev_model import BYD_ATTO_3, NISSAN_LEAF_40, TESLA_MODEL_3_RWD, EVProfile
from services.csv_loader import TripDataset, load_sample_dataset, parse_csv_string


# ======================================================================
# SymPy Ground-Truth Verification Helpers (NFR-02, NFR-03, NFR-04, NFR-05)
# ======================================================================


def sympy_exact_root(expr: sp.Expr, sym: sp.Symbol, guess: float) -> float:
    """Return high-precision numerical root of expr == 0 near guess via SymPy nsolve."""
    return float(sp.nsolve(expr, sym, guess))


def sympy_exact_derivative(expr: sp.Expr, sym: sp.Symbol, x_val: float) -> float:
    """Evaluate exact symbolic first derivative df/dx at x_val."""
    return float(sp.diff(expr, sym).subs(sym, x_val).evalf())


def sympy_exact_integral(expr: sp.Expr, sym: sp.Symbol, a: float, b: float) -> float:
    """Evaluate exact symbolic definite integral of expr over [a, b]."""
    return float(sp.integrate(expr, (sym, a, b)).evalf())


def sympy_exact_ode_solution(
    ode_rhs: sp.Expr,
    x_sym: sp.Symbol,
    y_func: sp.Function,
    x0: float,
    y0: float,
) -> sp.Expr:
    """Solve first-order ODE dy/dx = ode_rhs with y(x0) = y0 symbolically via SymPy dsolve."""
    eq = sp.Eq(sp.diff(y_func(x_sym), x_sym), ode_rhs)
    sol = sp.dsolve(eq, y_func(x_sym), ics={y_func(x0): y0})
    return sp.simplify(sol.rhs)


def sympy_exact_extrema(expr: sp.Expr, sym: sp.Symbol, a: float, b: float) -> Dict[str, Tuple[float, float]]:
    """Return exact global minimum and maximum (x, f(x)) of expr on [a, b] via SymPy."""
    deriv = sp.diff(expr, sym)
    crit = []
    for sol in sp.solve(sp.Eq(deriv, 0), sym):
        c_val = complex(sol.evalf())
        if abs(c_val.imag) < 1e-8 and a < c_val.real < b:
            crit.append(float(c_val.real))
    candidates = [a, b] + crit
    pairs = [(cx, float(expr.subs(sym, cx).evalf())) for cx in candidates]
    return {
        "min": min(pairs, key=lambda p: p[1]),
        "max": max(pairs, key=lambda p: p[1]),
    }


# ======================================================================
# Reusable Pytest Fixtures
# ======================================================================


@pytest.fixture
def temp_db(tmp_path: Path) -> EcoRouteDB:
    """Initialized temporary SQLite database with 5 tables and 3 EV presets."""
    return init_db(tmp_path / "test_ecoroute.db")


@pytest.fixture
def tesla_profile() -> EVProfile:
    return TESLA_MODEL_3_RWD


@pytest.fixture
def byd_profile() -> EVProfile:
    return BYD_ATTO_3


@pytest.fixture
def leaf_profile() -> EVProfile:
    return NISSAN_LEAF_40


@pytest.fixture
def sample_urban_dataset() -> TripDataset:
    return load_sample_dataset("urban_stop_and_go")


@pytest.fixture
def sample_highway_dataset() -> TripDataset:
    return load_sample_dataset("highway_cruise")


@pytest.fixture
def sample_karachi_dataset() -> TripDataset:
    return load_sample_dataset("mixed_karachi_commute")


@pytest.fixture
def synthetic_constant_speed_cycle() -> TripDataset:
    """Irregular timestamps at strictly constant 72 km/h (a(t) = 0 everywhere)."""
    csv_text = (
        "time_sec,speed_kmh\n"
        "0,72.0\n"
        "4,72.0\n"
        "11,72.0\n"
        "18,72.0\n"
        "25,72.0\n"
        "36,72.0\n"
        "45,72.0\n"
        "60,72.0\n"
    )
    return parse_csv_string(csv_text, trip_name="Constant 72 km/h Cruise")


@pytest.fixture
def synthetic_short_trip_cycle() -> TripDataset:
    """Short 20-second urban launch where SoC remains > 99% on a single pass."""
    csv_text = (
        "time_sec,speed_kmh\n"
        "0,0.0\n"
        "3,18.0\n"
        "7,36.0\n"
        "12,42.0\n"
        "16,24.0\n"
        "20,0.0\n"
    )
    return parse_csv_string(csv_text, trip_name="Short 20s Launch")


@pytest.fixture
def synthetic_cubic_cycle() -> Tuple[List[float], List[float], sp.Expr, sp.Symbol]:
    """Exact cubic speed profile v(t) on uneven timestamps with SymPy expression."""
    t_sym = sp.Symbol("t")
    expr = sp.Rational(1, 500) * t_sym**3 - sp.Rational(3, 25) * t_sym**2 + 2 * t_sym + 20
    f = sp.lambdify(t_sym, expr, "math")
    ts = [0.0, 3.0, 7.0, 12.0, 18.0, 25.0, 31.0, 40.0]
    vs = [f(ti) for ti in ts]
    return ts, vs, expr, t_sym
