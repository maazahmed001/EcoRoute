"""Numerical Optimization — Golden Section Search for EV Eco-Cruising Speed (Lab 13).

Unified from Maaz Ahmed's Lab 13 implementation and Omer Siddiqui's generic optimizer helpers.
Implements SRS Section 3.3, FR-10.1 - FR-10.3, NFR-02, and Tickets #33-#34:
- Derivative-free Golden Section Search for both minimization (min Wh/km) and
  maximization (max cruising range in km) of unimodal functions.
- Records full bracket-shrinking iteration history (k, a, b, x1, x2, f1, f2, width).
- Symbolic Extreme Value Theorem (EVT) cross-verification via SymPy f'(v) = 0.
- Sensitivity sweeps showing how optimal cruising speed v* shifts with AC load,
  headwind, and passenger mass payload.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence

from ecoroute_core.types import OptimizationResult

GOLDEN_RATIO = (1.0 + math.sqrt(5.0)) / 2.0  # phi ~= 1.618033988749895
INV_PHI = GOLDEN_RATIO - 1.0  # 1 / phi ~= 0.6180339887498949


def _validate_interval(a: float, b: float, tol: float, max_iter: int) -> tuple[float, float, float, int]:
    a_f, b_f, tol_f = float(a), float(b), float(tol)
    if not all(math.isfinite(v) for v in (a_f, b_f, tol_f)):
        raise ValueError("Bounds a, b, and tol must be finite numbers.")
    if a_f >= b_f:
        raise ValueError(f"Lower bound a ({a_f}) must be strictly less than upper bound b ({b_f}).")
    if tol_f <= 0.0:
        raise ValueError(f"Tolerance tol must be > 0, got {tol_f}.")
    if max_iter < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}.")
    return a_f, b_f, tol_f, int(max_iter)


def golden_section_min(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-5,
    max_iter: int = 200,
) -> OptimizationResult:
    """Find the minimum of a unimodal function f(x) on [a, b] via Golden Section Search (Lab 13)."""
    left, right, tol_f, limit = _validate_interval(a, b, tol, max_iter)

    x1 = right - (right - left) / GOLDEN_RATIO
    x2 = left + (right - left) / GOLDEN_RATIO
    f1 = float(f(x1))
    f2 = float(f(x2))
    if not (math.isfinite(f1) and math.isfinite(f2)):
        raise ValueError("Objective function returned non-finite values inside [a, b].")
    evals = 2

    history: List[Dict[str, float]] = []
    converged = False
    iters = 0

    for k in range(1, limit + 1):
        iters = k
        width = right - left
        history.append(
            {
                "k": float(k),
                "iter": float(k),
                "a": left,
                "b": right,
                "x1": x1,
                "x2": x2,
                "f1": f1,
                "f2": f2,
                "f_x1": f1,
                "f_x2": f2,
                "width": width,
            }
        )
        if width <= tol_f:
            converged = True
            break

        if f1 < f2:
            right = x2
            x2 = x1
            f2 = f1
            x1 = right - (right - left) / GOLDEN_RATIO
            f1 = float(f(x1))
            evals += 1
        else:
            left = x1
            x1 = x2
            f1 = f2
            x2 = left + (right - left) / GOLDEN_RATIO
            f2 = float(f(x2))
            evals += 1

    if not converged and (right - left) <= tol_f:
        converged = True

    x_opt = 0.5 * (left + right)
    f_opt = float(f(x_opt))
    evals += 1

    return OptimizationResult(
        method="golden_section_min",
        x_opt=x_opt,
        f_opt=f_opt,
        iterations=iters,
        converged=converged,
        history=history,
        metadata={
            "initial_bracket": (float(a), float(b)),
            "final_bracket": (left, right),
            "final_width": right - left,
            "tolerance": tol_f,
            "function_evals": evals,
            "golden_ratio": GOLDEN_RATIO,
        },
    )


def golden_section_max(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-5,
    max_iter: int = 200,
) -> OptimizationResult:
    """Find the maximum of a unimodal function f(x) on [a, b] via Golden Section Search (Lab 13)."""
    left, right, tol_f, limit = _validate_interval(a, b, tol, max_iter)

    x1 = right - (right - left) / GOLDEN_RATIO
    x2 = left + (right - left) / GOLDEN_RATIO
    f1 = float(f(x1))
    f2 = float(f(x2))
    if not (math.isfinite(f1) and math.isfinite(f2)):
        raise ValueError("Objective function returned non-finite values inside [a, b].")
    evals = 2

    history: List[Dict[str, float]] = []
    converged = False
    iters = 0

    for k in range(1, limit + 1):
        iters = k
        width = right - left
        history.append(
            {
                "k": float(k),
                "iter": float(k),
                "a": left,
                "b": right,
                "x1": x1,
                "x2": x2,
                "f1": f1,
                "f2": f2,
                "f_x1": f1,
                "f_x2": f2,
                "width": width,
            }
        )
        if width <= tol_f:
            converged = True
            break

        if f1 > f2:
            right = x2
            x2 = x1
            f2 = f1
            x1 = right - (right - left) / GOLDEN_RATIO
            f1 = float(f(x1))
            evals += 1
        else:
            left = x1
            x1 = x2
            f1 = f2
            x2 = left + (right - left) / GOLDEN_RATIO
            f2 = float(f(x2))
            evals += 1

    if not converged and (right - left) <= tol_f:
        converged = True

    x_opt = 0.5 * (left + right)
    f_opt = float(f(x_opt))
    evals += 1

    return OptimizationResult(
        method="golden_section_max",
        x_opt=x_opt,
        f_opt=f_opt,
        iterations=iters,
        converged=converged,
        history=history,
        metadata={
            "initial_bracket": (float(a), float(b)),
            "final_bracket": (left, right),
            "final_width": right - left,
            "tolerance": tol_f,
            "function_evals": evals,
            "golden_ratio": GOLDEN_RATIO,
        },
    )


def optimize_eco_cruising_speed(
    wh_per_km_fn: Callable[[float], float],
    range_km_fn: Callable[[float], float],
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    tol: float = 1e-5,
) -> Dict[str, Any]:
    """Minimize Wh/km and maximize Range(v) over [v_min_kmh, v_max_kmh] via Golden Section."""
    min_wh = golden_section_min(wh_per_km_fn, v_min_kmh, v_max_kmh, tol=tol)
    max_rng = golden_section_max(range_km_fn, v_min_kmh, v_max_kmh, tol=tol)
    return {
        "min_wh_result": min_wh,
        "max_range_result": max_rng,
        "optimal_speed_kmh": min_wh.x_opt,
        "min_wh_per_km": min_wh.f_opt,
        "max_range_km": max_rng.f_opt,
        "speed_agreement_kmh": abs(min_wh.x_opt - max_rng.x_opt),
    }


def sensitivity_sweep_eco_speed(
    evaluator: Callable[[float, float], float],
    param_values: Sequence[float],
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    tol: float = 1e-4,
    battery_capacity_kwh: float = 60.0,
) -> List[Dict[str, float]]:
    """Run Golden Section Search across a parameter sweep (AC load, mass, or headwind)."""
    rows: List[Dict[str, float]] = []
    for pval in param_values:
        p = float(pval)
        res = golden_section_min(lambda v, pv=p: evaluator(v, pv), v_min_kmh, v_max_kmh, tol=tol)
        max_range = (battery_capacity_kwh * 1000.0) / res.f_opt if res.f_opt > 0.0 else math.inf
        rows.append(
            {
                "param_value": p,
                "optimal_speed_kmh": res.x_opt,
                "min_wh_per_km": res.f_opt,
                "max_range_km": max_range,
                "iterations": float(res.iterations),
            }
        )
    return rows


def verify_optimal_speed_evt(
    profile: Any,
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    modifiers: Optional[Any] = None,
) -> Dict[str, Any]:
    """Cross-verify optimal cruising speed analytically via SymPy Extreme Value Theorem (Lab 3 + Lab 13)."""
    import sympy as sp
    from physics.ev_model import AIR_DENSITY_KG_M3, GRAVITY_M_S2, RuntimeModifiers, steady_state_wh_per_km

    mod = modifiers or RuntimeModifiers()
    eff_mass = profile.mass_kg + mod.payload_kg
    eff_ac_w = (profile.ac_power_kw if mod.ac_power_kw is None else mod.ac_power_kw) * 1000.0
    v_wind_ms = mod.headwind_kmh / 3.6
    theta = math.atan(mod.grade_pct / 100.0)

    v_kmh = sp.Symbol("v", positive=True, real=True)
    v_ms = v_kmh / sp.Rational(18, 5)

    f_aero = sp.Float(0.5 * AIR_DENSITY_KG_M3 * profile.drag_coeff * profile.frontal_area_m2) * (v_ms + v_wind_ms) ** 2
    f_roll = sp.Float(profile.rolling_resistance * eff_mass * GRAVITY_M_S2 * math.cos(theta))
    f_grade = sp.Float(eff_mass * GRAVITY_M_S2 * math.sin(theta))

    p_wheel_w = (f_aero + f_roll + f_grade) * v_ms
    p_batt_w = p_wheel_w / sp.Float(profile.drive_efficiency) + sp.Float(eff_ac_w)
    e_wh_per_km = p_batt_w / v_kmh

    deriv = sp.diff(e_wh_per_km, v_kmh)
    candidates: List[float] = [float(v_min_kmh), float(v_max_kmh)]

    try:
        roots = sp.nroots(sp.together(deriv).as_numer_denom()[0])
        for r in roots:
            if abs(sp.im(r)) < 1e-8:
                rv = float(sp.re(r))
                if v_min_kmh < rv < v_max_kmh:
                    candidates.append(rv)
    except Exception:
        pass

    evaluated = [(v_cand, steady_state_wh_per_km(profile, v_cand, modifiers=mod)) for v_cand in candidates]
    best_v, best_wh = min(evaluated, key=lambda pair: pair[1])
    worst_v, worst_wh = max(evaluated, key=lambda pair: pair[1])

    return {
        "evt_optimal_speed_kmh": best_v,
        "evt_min_wh_per_km": best_wh,
        "evt_worst_speed_kmh": worst_v,
        "evt_max_wh_per_km": worst_wh,
        "candidates": evaluated,
        "symbolic_expr": str(sp.simplify(e_wh_per_km)),
        "symbolic_derivative": str(sp.simplify(deriv)),
    }


def find_optimal_cruising_speed(
    profile: Any,
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    tol: float = 1e-5,
    modifiers: Optional[Any] = None,
    verify_with_evt: bool = True,
) -> Dict[str, Any]:
    """Find optimal constant cruising speed v* minimizing Wh/km and maximizing range (Ticket #33)."""
    from physics.ev_model import RuntimeModifiers, steady_state_power_kw, steady_state_range_km, steady_state_wh_per_km

    mod = modifiers or RuntimeModifiers()

    min_wh_res = golden_section_min(
        lambda v: steady_state_wh_per_km(profile, v, modifiers=mod),
        a=v_min_kmh,
        b=v_max_kmh,
        tol=tol,
    )
    max_range_res = golden_section_max(
        lambda v: steady_state_range_km(profile, v, modifiers=mod),
        a=v_min_kmh,
        b=v_max_kmh,
        tol=tol,
    )

    v_opt = min_wh_res.x_opt
    min_wh = min_wh_res.f_opt
    max_range = steady_state_range_km(profile, v_opt, modifiers=mod)
    opt_power_kw = steady_state_power_kw(profile, v_opt, modifiers=mod)

    evt_check = (
        verify_optimal_speed_evt(profile, v_min_kmh=v_min_kmh, v_max_kmh=v_max_kmh, modifiers=mod)
        if verify_with_evt
        else None
    )
    evt_diff = abs(v_opt - evt_check["evt_optimal_speed_kmh"]) if evt_check else None

    return {
        "optimal_speed_kmh": v_opt,
        "min_wh_per_km": min_wh,
        "max_range_km": max_range,
        "optimal_power_kw": opt_power_kw,
        "min_wh_result": min_wh_res,
        "max_range_result": max_range_res,
        "evt_verification": evt_check,
        "abs_diff_vs_evt_kmh": evt_diff,
        "speed_agreement_kmh": abs(min_wh_res.x_opt - max_range_res.x_opt),
    }


def build_speed_efficiency_curve(
    profile: Any,
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    num_points: int = 120,
    modifiers: Optional[Any] = None,
) -> List[Dict[str, float]]:
    """Sample Wh/km, Range (km), and steady-state Power (kW) across a speed range for plotting."""
    from physics.ev_model import RuntimeModifiers, steady_state_power_kw, steady_state_range_km, steady_state_wh_per_km

    if num_points < 2:
        raise ValueError("num_points must be >= 2.")
    mod = modifiers or RuntimeModifiers()
    step = (float(v_max_kmh) - float(v_min_kmh)) / (num_points - 1)
    rows: List[Dict[str, float]] = []
    for i in range(num_points):
        v = float(v_min_kmh) + i * step
        rows.append(
            {
                "speed_kmh": v,
                "power_kw": steady_state_power_kw(profile, v, modifiers=mod),
                "wh_per_km": steady_state_wh_per_km(profile, v, modifiers=mod),
                "range_km": steady_state_range_km(profile, v, modifiers=mod),
            }
        )
    return rows


def sweep_ac_sensitivity(
    profile: Any,
    ac_values_kw: Sequence[float] = (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0),
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    base_modifiers: Optional[Any] = None,
) -> List[Dict[str, float]]:
    """Sweep AC power load (0-4 kW) and measure optimal cruising speed v* & max range (Ticket #34)."""
    from dataclasses import replace
    from physics.ev_model import RuntimeModifiers

    base = base_modifiers or RuntimeModifiers()
    rows: List[Dict[str, float]] = []
    for ac_kw in ac_values_kw:
        mod = replace(base, ac_power_kw=float(ac_kw))
        res = find_optimal_cruising_speed(
            profile, v_min_kmh=v_min_kmh, v_max_kmh=v_max_kmh, modifiers=mod, verify_with_evt=False
        )
        rows.append(
            {
                "ac_power_kw": float(ac_kw),
                "optimal_speed_kmh": res["optimal_speed_kmh"],
                "min_wh_per_km": res["min_wh_per_km"],
                "max_range_km": res["max_range_km"],
            }
        )
    return rows


def sweep_headwind_sensitivity(
    profile: Any,
    headwind_values_kmh: Sequence[float] = (0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 40.0),
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    base_modifiers: Optional[Any] = None,
) -> List[Dict[str, float]]:
    """Sweep headwind speed (0-40 km/h) and measure optimal cruising speed v* & max range (Ticket #34)."""
    from dataclasses import replace
    from physics.ev_model import RuntimeModifiers

    base = base_modifiers or RuntimeModifiers()
    rows: List[Dict[str, float]] = []
    for wind in headwind_values_kmh:
        mod = replace(base, headwind_kmh=float(wind))
        res = find_optimal_cruising_speed(
            profile, v_min_kmh=v_min_kmh, v_max_kmh=v_max_kmh, modifiers=mod, verify_with_evt=False
        )
        rows.append(
            {
                "headwind_kmh": float(wind),
                "optimal_speed_kmh": res["optimal_speed_kmh"],
                "min_wh_per_km": res["min_wh_per_km"],
                "max_range_km": res["max_range_km"],
            }
        )
    return rows


def sweep_payload_sensitivity(
    profile: Any,
    payload_values_kg: Sequence[float] = (0.0, 75.0, 150.0, 225.0, 300.0, 400.0),
    v_min_kmh: float = 15.0,
    v_max_kmh: float = 160.0,
    base_modifiers: Optional[Any] = None,
) -> List[Dict[str, float]]:
    """Sweep passenger/cargo payload mass (+0 to +400 kg) and measure v* & max range (Ticket #34)."""
    from dataclasses import replace
    from physics.ev_model import RuntimeModifiers

    base = base_modifiers or RuntimeModifiers()
    rows: List[Dict[str, float]] = []
    for extra_kg in payload_values_kg:
        mod = replace(base, payload_kg=float(extra_kg))
        res = find_optimal_cruising_speed(
            profile, v_min_kmh=v_min_kmh, v_max_kmh=v_max_kmh, modifiers=mod, verify_with_evt=False
        )
        rows.append(
            {
                "payload_kg": float(extra_kg),
                "total_mass_kg": profile.mass_kg + float(extra_kg),
                "optimal_speed_kmh": res["optimal_speed_kmh"],
                "min_wh_per_km": res["min_wh_per_km"],
                "max_range_km": res["max_range_km"],
            }
        )
    return rows
