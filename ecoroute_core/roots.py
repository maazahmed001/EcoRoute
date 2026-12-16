"""From-scratch root-finding algorithms & EV battery depletion benchmarker (GSL-321 Labs 4 & 5).

Implements SRS FR-09.1 - FR-09.4, NFR-02, NFR-06, and Issues #30, #31, #32:
- Lab 4 (Bracketing): Bisection Method & False Position (Regula Falsi) with IVT
  bracket validation and stagnation detection.
- Lab 5 (Open): Newton-Raphson Method (exact or central-difference derivative with
  zero-derivative safeguard |df| < 1e-15) & Fixed-Point Iteration (with |g'(x0)| < 1
  contraction check and overflow/divergence safeguard).
- Continuous SoC(t) callable builder (with automatic repeating-cycle projection for
  short drive cycles) and 4-method convergence benchmarker for 0% empty & 15% reserve.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ecoroute_core.calculus import intermediate_value_theorem
from ecoroute_core.types import IVTResult, RootResult

DEFAULT_DERIV_EPS = 1e-15
DEFAULT_FD_STEP = 1e-6


def _validate_solver_params(tol: float, max_iter: int) -> Tuple[float, int]:
    tol_f = float(tol)
    max_i = int(max_iter)
    if not math.isfinite(tol_f) or tol_f <= 0.0:
        raise ValueError(f"Tolerance tol must be finite and > 0, got {tol}.")
    if max_i < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}.")
    return tol_f, max_i


def _safe_eval(fn: Callable[[float], float], x: float) -> Tuple[bool, float, str]:
    """Evaluate scalar callable guarding OverflowError, ZeroDivisionError, and NaN/Inf."""
    try:
        val = float(fn(x))
    except (OverflowError, ZeroDivisionError, ValueError, TypeError) as exc:
        return False, math.nan, f"{type(exc).__name__} at x={x:.6g}: {exc}"
    if not math.isfinite(val):
        return False, math.nan, f"Non-finite output ({val}) encountered at x={x:.6g}."
    return True, val, ""


def _central_diff(f: Callable[[float], float], x: float, h: float = DEFAULT_FD_STEP) -> Tuple[bool, float, str]:
    """Estimate f'(x) via central difference (f(x+h) - f(x-h)) / (2h)."""
    step = max(h, abs(x) * 1e-7)
    ok_p, fp, err_p = _safe_eval(f, x + step)
    ok_m, fm, err_m = _safe_eval(f, x - step)
    if not (ok_p and ok_m):
        return False, math.nan, err_p or err_m
    deriv = (fp - fm) / (2.0 * step)
    if not math.isfinite(deriv):
        return False, math.nan, f"Non-finite numerical derivative at x={x:.6g}."
    return True, deriv, ""


def check_ivt_bracket(
    f: Callable[[float], float],
    a: float,
    b: float,
    target: float = 0.0,
) -> IVTResult:
    """Validate bracketing precondition f(a) * f(b) < 0 via the Intermediate Value Theorem."""
    return intermediate_value_theorem(f, a, b, target=target)


# ======================================================================
# Lab 4: Bisection Method & False Position (Regula Falsi)
# ======================================================================


def bisection(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-6,
    max_iter: int = 100,
) -> RootResult:
    """Find a root of f(x) = 0 on [a, b] using the Bisection Method (Lab 4).

    Never crashes on unbracketed intervals: validates IVT cleanly and returns
    ``RootResult(converged=False, warning=...)`` if ``f(a) * f(b) > 0``.
    """
    tol_f, max_i = _validate_solver_params(tol, max_iter)
    a_f, b_f = float(a), float(b)
    if not (math.isfinite(a_f) and math.isfinite(b_f)) or b_f <= a_f:
        return RootResult(
            method="bisection",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Invalid bracket [{a}, {b}]: expected finite a < b.",
            warning="Invalid bracket bounds.",
        )

    ok_a, fa, err_a = _safe_eval(f, a_f)
    ok_b, fb, err_b = _safe_eval(f, b_f)
    if not (ok_a and ok_b):
        msg = err_a or err_b
        return RootResult(
            method="bisection",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Endpoint evaluation failed: {msg}",
            warning=msg,
        )

    if abs(fa) <= tol_f:
        return RootResult(
            method="bisection",
            root=a_f,
            f_root=fa,
            iterations=0,
            converged=True,
            history=[{"k": 0, "a": a_f, "b": b_f, "x_k": a_f, "f_x": fa, "abs_error": 0.0, "bracket_width": b_f - a_f}],
            message=f"Left endpoint a = {a_f:.6g} already satisfies |f(a)| <= {tol_f:g}.",
        )
    if abs(fb) <= tol_f:
        return RootResult(
            method="bisection",
            root=b_f,
            f_root=fb,
            iterations=0,
            converged=True,
            history=[{"k": 0, "a": a_f, "b": b_f, "x_k": b_f, "f_x": fb, "abs_error": 0.0, "bracket_width": b_f - a_f}],
            message=f"Right endpoint b = {b_f:.6g} already satisfies |f(b)| <= {tol_f:g}.",
        )

    if fa * fb > 0.0:
        msg = (
            f"Unbracketed interval [{a_f:.6g}, {b_f:.6g}]: f(a)={fa:.6g} and f(b)={fb:.6g} "
            "have the same sign (IVT precondition f(a)*f(b) < 0 not satisfied)."
        )
        return RootResult(
            method="bisection",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=msg,
            warning=msg,
        )

    history: List[Dict[str, float]] = []
    lo, hi = a_f, b_f
    flo, fhi = fa, fb
    prev_c: Optional[float] = None
    c = 0.5 * (lo + hi)
    fc = math.nan

    for k in range(1, max_i + 1):
        c = 0.5 * (lo + hi)
        ok_c, fc, err_c = _safe_eval(f, c)
        if not ok_c:
            return RootResult(
                method="bisection",
                root=c,
                f_root=math.nan,
                iterations=k,
                converged=False,
                history=history,
                message=f"Function evaluation failed at iteration {k}: {err_c}",
                warning=err_c,
            )

        abs_err = abs(c - prev_c) if prev_c is not None else 0.5 * (hi - lo)
        rel_err = abs_err / abs(c) if abs(c) > 1e-15 else abs_err
        width = hi - lo
        history.append(
            {
                "k": float(k),
                "a": lo,
                "b": hi,
                "x_k": c,
                "f_x": fc,
                "abs_error": abs_err,
                "rel_error": rel_err,
                "bracket_width": width,
            }
        )

        if abs(fc) <= tol_f or 0.5 * width <= tol_f or (prev_c is not None and abs_err <= tol_f):
            return RootResult(
                method="bisection",
                root=c,
                f_root=fc,
                iterations=k,
                converged=True,
                history=history,
                message=f"Bisection converged in {k} iterations to x = {c:.8g} (|f(x)| = {abs(fc):.3e}).",
            )

        if flo * fc < 0.0:
            hi, fhi = c, fc
        else:
            lo, flo = c, fc
        prev_c = c

    warn = f"Bisection reached max_iter={max_i} without satisfying tol={tol_f:g} (|f(x)|={abs(fc):.3e})."
    return RootResult(
        method="bisection",
        root=c,
        f_root=fc,
        iterations=max_i,
        converged=False,
        history=history,
        message=warn,
        warning=warn,
    )


def false_position(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-6,
    max_iter: int = 100,
    stagnation_threshold: int = 5,
) -> RootResult:
    """Find a root of f(x) = 0 on [a, b] using False Position / Regula Falsi (Lab 4).

    Records full iteration history and flags one-sided endpoint stagnation whenever
    either bracket endpoint remains unchanged for ``>= stagnation_threshold`` consecutive steps.
    """
    tol_f, max_i = _validate_solver_params(tol, max_iter)
    a_f, b_f = float(a), float(b)
    if not (math.isfinite(a_f) and math.isfinite(b_f)) or b_f <= a_f:
        return RootResult(
            method="false_position",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Invalid bracket [{a}, {b}]: expected finite a < b.",
            warning="Invalid bracket bounds.",
        )

    ok_a, fa, err_a = _safe_eval(f, a_f)
    ok_b, fb, err_b = _safe_eval(f, b_f)
    if not (ok_a and ok_b):
        msg = err_a or err_b
        return RootResult(
            method="false_position",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Endpoint evaluation failed: {msg}",
            warning=msg,
        )

    if abs(fa) <= tol_f:
        return RootResult(
            method="false_position",
            root=a_f,
            f_root=fa,
            iterations=0,
            converged=True,
            history=[{"k": 0, "a": a_f, "b": b_f, "x_k": a_f, "f_x": fa, "abs_error": 0.0, "bracket_width": b_f - a_f}],
            message=f"Left endpoint a = {a_f:.6g} already satisfies |f(a)| <= {tol_f:g}.",
        )
    if abs(fb) <= tol_f:
        return RootResult(
            method="false_position",
            root=b_f,
            f_root=fb,
            iterations=0,
            converged=True,
            history=[{"k": 0, "a": a_f, "b": b_f, "x_k": b_f, "f_x": fb, "abs_error": 0.0, "bracket_width": b_f - a_f}],
            message=f"Right endpoint b = {b_f:.6g} already satisfies |f(b)| <= {tol_f:g}.",
        )

    if fa * fb > 0.0:
        msg = (
            f"Unbracketed interval [{a_f:.6g}, {b_f:.6g}]: f(a)={fa:.6g} and f(b)={fb:.6g} "
            "have the same sign (IVT precondition f(a)*f(b) < 0 not satisfied)."
        )
        return RootResult(
            method="false_position",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=msg,
            warning=msg,
        )

    history: List[Dict[str, float]] = []
    lo, hi = a_f, b_f
    flo, fhi = fa, fb
    prev_c: Optional[float] = None
    c = lo
    fc = math.nan
    left_stuck = 0
    right_stuck = 0
    max_stuck = 0
    stagnated_side = ""

    for k in range(1, max_i + 1):
        denom = fhi - flo
        if abs(denom) < DEFAULT_DERIV_EPS:
            warn = f"Secant denominator f(b)-f(a) near zero ({denom:.3e}) at iteration {k}."
            return RootResult(
                method="false_position",
                root=c,
                f_root=fc,
                iterations=k - 1,
                converged=False,
                history=history,
                message=warn,
                warning=warn,
            )

        c = lo - flo * (hi - lo) / denom
        ok_c, fc, err_c = _safe_eval(f, c)
        if not ok_c:
            return RootResult(
                method="false_position",
                root=c,
                f_root=math.nan,
                iterations=k,
                converged=False,
                history=history,
                message=f"Function evaluation failed at iteration {k}: {err_c}",
                warning=err_c,
            )

        abs_err = abs(c - prev_c) if prev_c is not None else abs(hi - lo)
        rel_err = abs_err / abs(c) if abs(c) > 1e-15 else abs_err
        width = hi - lo
        history.append(
            {
                "k": float(k),
                "a": lo,
                "b": hi,
                "x_k": c,
                "f_x": fc,
                "abs_error": abs_err,
                "rel_error": rel_err,
                "bracket_width": width,
            }
        )

        if abs(fc) <= tol_f or (prev_c is not None and abs_err <= tol_f):
            warning = ""
            if max_stuck >= stagnation_threshold:
                warning = (
                    f"False Position endpoint stagnation detected ({stagnated_side} endpoint "
                    f"remained fixed for {max_stuck} consecutive iterations)."
                )
            return RootResult(
                method="false_position",
                root=c,
                f_root=fc,
                iterations=k,
                converged=True,
                history=history,
                message=f"False Position converged in {k} iterations to x = {c:.8g} (|f(x)| = {abs(fc):.3e}).",
                warning=warning,
                metadata={
                    "max_consecutive_stagnation": max_stuck,
                    "stagnation_detected": max_stuck >= stagnation_threshold,
                },
            )

        if flo * fc < 0.0:
            hi, fhi = c, fc
            left_stuck += 1
            right_stuck = 0
            if left_stuck > max_stuck:
                max_stuck = left_stuck
                stagnated_side = "left"
        else:
            lo, flo = c, fc
            right_stuck += 1
            left_stuck = 0
            if right_stuck > max_stuck:
                max_stuck = right_stuck
                stagnated_side = "right"
        prev_c = c

    stag_note = (
        f" One-sided stagnation detected ({stagnated_side} endpoint fixed {max_stuck} times)."
        if max_stuck >= stagnation_threshold
        else ""
    )
    warn = f"False Position reached max_iter={max_i} without converging (|f(x)|={abs(fc):.3e}).{stag_note}"
    return RootResult(
        method="false_position",
        root=c,
        f_root=fc,
        iterations=max_i,
        converged=False,
        history=history,
        message=warn,
        warning=warn,
        metadata={
            "max_consecutive_stagnation": max_stuck,
            "stagnation_detected": max_stuck >= stagnation_threshold,
        },
    )


# ======================================================================
# Lab 5: Newton-Raphson Method & Fixed-Point Iteration
# ======================================================================


def newton_raphson(
    f: Callable[[float], float],
    df: Optional[Callable[[float], float]] = None,
    x0: float = 0.0,
    tol: float = 1e-6,
    max_iter: int = 100,
    derivative_eps: float = DEFAULT_DERIV_EPS,
    fd_step: float = DEFAULT_FD_STEP,
    max_magnitude: float = 1e12,
) -> RootResult:
    """Find a root of f(x) = 0 using Newton-Raphson with zero-slope and divergence guards (Lab 5).

    If ``df`` is ``None``, automatically computes a central-difference numerical
    derivative fallback ``(f(x + h) - f(x - h)) / (2h)``.
    """
    tol_f, max_i = _validate_solver_params(tol, max_iter)
    x = float(x0)
    if not math.isfinite(x):
        return RootResult(
            method="newton_raphson",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Initial guess x0 must be finite, got {x0}.",
            warning="Non-finite initial guess.",
        )

    history: List[Dict[str, float]] = []
    used_fd = df is None

    ok_f, fx, err_f = _safe_eval(f, x)
    if not ok_f:
        return RootResult(
            method="newton_raphson",
            root=x,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Initial evaluation failed: {err_f}",
            warning=err_f,
        )

    if abs(fx) <= tol_f:
        return RootResult(
            method="newton_raphson",
            root=x,
            f_root=fx,
            iterations=0,
            converged=True,
            history=[{"k": 0, "x_k": x, "f_x": fx, "df_x": math.nan, "abs_error": 0.0, "rel_error": 0.0}],
            message=f"Initial guess x0 = {x:.6g} already satisfies |f(x0)| <= {tol_f:g}.",
            metadata={"used_numerical_derivative": used_fd},
        )

    for k in range(1, max_i + 1):
        if df is not None:
            ok_d, dfx, err_d = _safe_eval(df, x)
        else:
            ok_d, dfx, err_d = _central_diff(f, x, h=fd_step)

        if not ok_d:
            return RootResult(
                method="newton_raphson",
                root=x,
                f_root=fx,
                iterations=k - 1,
                converged=False,
                history=history,
                message=f"Derivative evaluation failed at iteration {k}: {err_d}",
                warning=err_d,
                metadata={"used_numerical_derivative": used_fd},
            )

        if abs(dfx) < derivative_eps:
            warn = (
                f"Zero or near-zero derivative detected at iteration {k} "
                f"(x={x:.6g}, |f'(x)|={abs(dfx):.3e} < {derivative_eps:.1e}); "
                "halting to prevent division by zero."
            )
            return RootResult(
                method="newton_raphson",
                root=x,
                f_root=fx,
                iterations=k - 1,
                converged=False,
                history=history,
                message=warn,
                warning=warn,
                metadata={"zero_derivative": True, "used_numerical_derivative": used_fd},
            )

        step = fx / dfx
        x_next = x - step
        if not math.isfinite(x_next) or abs(x_next) > max_magnitude:
            warn = f"Newton-Raphson diverged at iteration {k} (next iterate x={x_next})."
            return RootResult(
                method="newton_raphson",
                root=x,
                f_root=fx,
                iterations=k,
                converged=False,
                history=history,
                message=warn,
                warning=warn,
                metadata={"diverged": True, "used_numerical_derivative": used_fd},
            )

        ok_next, fx_next, err_next = _safe_eval(f, x_next)
        if not ok_next:
            return RootResult(
                method="newton_raphson",
                root=x,
                f_root=fx,
                iterations=k,
                converged=False,
                history=history,
                message=f"Function evaluation failed at iteration {k}: {err_next}",
                warning=err_next,
                metadata={"used_numerical_derivative": used_fd},
            )

        abs_err = abs(x_next - x)
        rel_err = abs_err / abs(x_next) if abs(x_next) > 1e-15 else abs_err
        history.append(
            {
                "k": float(k),
                "x_k": x_next,
                "f_x": fx_next,
                "df_x": dfx,
                "abs_error": abs_err,
                "rel_error": rel_err,
            }
        )
        x, fx = x_next, fx_next

        if abs(fx) <= tol_f or abs_err <= tol_f:
            return RootResult(
                method="newton_raphson",
                root=x,
                f_root=fx,
                iterations=k,
                converged=True,
                history=history,
                message=f"Newton-Raphson converged in {k} iterations to x = {x:.8g} (|f(x)| = {abs(fx):.3e}).",
                metadata={"used_numerical_derivative": used_fd},
            )

    warn = f"Newton-Raphson reached max_iter={max_i} without converging (|f(x)|={abs(fx):.3e})."
    return RootResult(
        method="newton_raphson",
        root=x,
        f_root=fx,
        iterations=max_i,
        converged=False,
        history=history,
        message=warn,
        warning=warn,
        metadata={"used_numerical_derivative": used_fd},
    )


def fixed_point(
    g: Callable[[float], float],
    x0: float,
    tol: float = 1e-6,
    max_iter: int = 100,
    dg: Optional[Callable[[float], float]] = None,
    max_magnitude: float = 1e12,
    fd_step: float = DEFAULT_FD_STEP,
) -> RootResult:
    """Solve x = g(x) via Fixed-Point Iteration with contraction & divergence guards (Lab 5).

    Checks contraction criterion ``|g'(x0)| < 1`` upfront (using ``dg`` if provided
    or central-difference fallback) and halts safely on overflow or divergence.
    """
    tol_f, max_i = _validate_solver_params(tol, max_iter)
    x = float(x0)
    if not math.isfinite(x):
        return RootResult(
            method="fixed_point",
            root=math.nan,
            f_root=math.nan,
            iterations=0,
            converged=False,
            message=f"Initial guess x0 must be finite, got {x0}.",
            warning="Non-finite initial guess.",
        )

    # Check contraction condition |g'(x0)| < 1
    if dg is not None:
        ok_dg, dg0, _ = _safe_eval(dg, x)
    else:
        ok_dg, dg0, _ = _central_diff(g, x, h=fd_step)
    contraction_rate = abs(dg0) if ok_dg else math.nan
    contraction_warning = ""
    if math.isfinite(contraction_rate) and contraction_rate >= 1.0:
        contraction_warning = (
            f"Contraction criterion violated at x0={x:.6g}: |g'(x0)| = {contraction_rate:.4g} >= 1; "
            "iteration may diverge."
        )

    history: List[Dict[str, float]] = []
    residual = math.nan
    for k in range(1, max_i + 1):
        ok_g, x_next, err_g = _safe_eval(g, x)
        if not ok_g or abs(x_next) > max_magnitude:
            detail = err_g or f"|x_{k}| = {abs(x_next):.3e} exceeded divergence guard {max_magnitude:.1e}."
            warn = f"Fixed-Point Iteration diverged at iteration {k}: {detail}"
            if contraction_warning:
                warn = f"{contraction_warning} {warn}"
            return RootResult(
                method="fixed_point",
                root=x,
                f_root=residual,
                iterations=k,
                converged=False,
                history=history,
                message=warn,
                warning=warn,
                metadata={"diverged": True, "contraction_rate_x0": contraction_rate},
            )

        abs_err = abs(x_next - x)
        rel_err = abs_err / abs(x_next) if abs(x_next) > 1e-15 else abs_err
        residual = x_next - x  # fixed point residual g(x) - x
        history.append(
            {
                "k": float(k),
                "x_k": x_next,
                "f_x": residual,
                "g_x": x_next,
                "abs_error": abs_err,
                "rel_error": rel_err,
            }
        )
        x = x_next

        if abs_err <= tol_f:
            return RootResult(
                method="fixed_point",
                root=x,
                f_root=residual,
                iterations=k,
                converged=True,
                history=history,
                message=f"Fixed-Point converged in {k} iterations to x = {x:.8g} (|dx| = {abs_err:.3e}).",
                warning=contraction_warning,
                metadata={"contraction_rate_x0": contraction_rate},
            )

    warn = (
        f"Fixed-Point reached max_iter={max_i} without converging (|dx|={abs(residual):.3e})."
    )
    if contraction_warning:
        warn = f"{contraction_warning} {warn}"
    return RootResult(
        method="fixed_point",
        root=x,
        f_root=residual,
        iterations=max_i,
        converged=False,
        history=history,
        message=warn,
        warning=warn,
        metadata={"contraction_rate_x0": contraction_rate},
    )


# ======================================================================
# Continuous EV SoC(t) Callable & 4-Method Convergence Benchmarker (#32)
# ======================================================================


def build_soc_curve_from_power(
    t_uniform: Sequence[float],
    p_batt_kw: Sequence[float],
    battery_capacity_kwh: float,
    initial_soc_pct: float = 100.0,
) -> Tuple[List[float], List[float]]:
    """Integrate battery power cumulatively via trapezoidal rule to produce an SoC(t) series."""
    ts = [float(ti) for ti in t_uniform]
    ps = [float(pi) for pi in p_batt_kw]
    if len(ts) != len(ps) or len(ts) < 2:
        raise ValueError("t_uniform and p_batt_kw must have identical lengths >= 2.")
    cap = float(battery_capacity_kwh)
    if cap <= 0.0:
        raise ValueError("battery_capacity_kwh must be > 0.")

    soc = [float(initial_soc_pct)]
    for i in range(len(ts) - 1):
        dt = ts[i + 1] - ts[i]
        avg_p_kw = 0.5 * (ps[i] + ps[i + 1])
        de_kwh = avg_p_kw * dt / 3600.0
        dsoc = -100.0 * de_kwh / cap
        soc.append(soc[-1] + dsoc)
    return ts, soc


def build_soc_callable(
    t_series: Sequence[float],
    soc_series: Sequence[float],
    target_soc: float = 0.0,
    allow_cycle_projection: bool = True,
) -> Dict[str, Any]:
    """Construct a continuous callable ``f(t) = SoC(t) - target_soc`` from ODE/power SoC output.

    If a single drive cycle does not deplete the battery to ``target_soc`` and
    ``allow_cycle_projection=True``, seamlessly projects repeating identical drive cycles
    (preserving the exact per-cycle drain profile ``delta_soc_per_cycle``) so root-finders
    can determine the exact depletion timestamp and full projected range.
    """
    ts = [float(ti) for ti in t_series]
    socs = [float(si) for si in soc_series]
    if len(ts) != len(socs) or len(ts) < 2:
        raise ValueError("t_series and soc_series must have identical length >= 2.")
    for i in range(len(ts) - 1):
        if ts[i + 1] <= ts[i]:
            raise ValueError("t_series must be strictly increasing.")

    t0 = ts[0]
    t_end = ts[-1]
    period = t_end - t0
    soc_start = socs[0]
    soc_end = socs[-1]
    drop_per_cycle = soc_start - soc_end  # positive means net drain
    target = float(target_soc)

    def _eval_within_cycle(tau: float) -> Tuple[float, float]:
        """Evaluate SoC and dSoC/dt at local cycle time tau in [0, period]."""
        if tau <= 0.0:
            slope = (socs[1] - socs[0]) / (ts[1] - ts[0])
            return socs[0], slope
        if tau >= period:
            slope = (socs[-1] - socs[-2]) / (ts[-1] - ts[-2])
            return socs[-1], slope
        # Binary search for segment [ts[lo], ts[lo+1]]
        target_t = t0 + tau
        lo, hi = 0, len(ts) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if ts[mid + 1] < target_t:
                lo = mid + 1
            else:
                hi = mid
        dt_seg = ts[lo + 1] - ts[lo]
        slope = (socs[lo + 1] - socs[lo]) / dt_seg
        val = socs[lo] + slope * (target_t - ts[lo])
        return val, slope

    def soc_of_t(t_query: float) -> float:
        rel = float(t_query) - t0
        if rel <= 0.0:
            return soc_start
        if rel <= period or not allow_cycle_projection:
            return _eval_within_cycle(min(rel, period))[0]
        cycles = int(math.floor(rel / period))
        rem = rel - cycles * period
        local_soc, _ = _eval_within_cycle(rem)
        return local_soc - cycles * drop_per_cycle

    def dsoc_dt(t_query: float) -> float:
        rel = float(t_query) - t0
        if rel <= 0.0:
            return _eval_within_cycle(0.0)[1]
        if rel <= period or not allow_cycle_projection:
            return _eval_within_cycle(min(rel, period))[1]
        rem = rel % period
        _, slope = _eval_within_cycle(rem)
        # Fallback to average cycle slope if local segment is instantaneously flat/regen
        if abs(slope) < 1e-9 and drop_per_cycle > 0.0:
            return -drop_per_cycle / period
        return slope

    def f_root(t_query: float) -> float:
        return soc_of_t(t_query) - target

    # Determine bracket [a, b] where f_root crosses 0
    projected = False
    projected_cycles = 1.0
    depletes = True
    bracket: Optional[Tuple[float, float]] = None
    reason = ""

    if soc_start <= target:
        bracket = (t0, t_end)
        reason = f"Initial SoC ({soc_start:.2f}%) is already at or below {target:.1f}% threshold."
    else:
        # Check if single cycle crosses target at any sample
        crossed_idx: Optional[int] = None
        for idx in range(1, len(socs)):
            if socs[idx] <= target:
                crossed_idx = idx
                break

        if crossed_idx is not None:
            bracket = (t0, ts[crossed_idx])
        elif not allow_cycle_projection:
            depletes = False
            bracket = (t0, t_end)
            reason = (
                f"Single {period:.0f}s drive cycle finishes at {soc_end:.2f}% SoC "
                f"(above {target:.1f}% threshold); enable repeating-cycle projection to forecast full depletion."
            )
        elif drop_per_cycle <= 1e-9:
            depletes = False
            bracket = (t0, t_end)
            reason = (
                f"Net SoC change over the cycle is {soc_end - soc_start:+.3f}% "
                "(regenerative/zero net drain); battery does not deplete under these conditions."
            )
        else:
            projected = True
            cycles_needed = (soc_start - target) / drop_per_cycle
            # Locate the earliest exact first-crossing segment so regen wiggles never
            # cause multiple roots inside the search bracket (all 4 methods agree tightly!)
            start_cycle = max(0, int(math.floor(cycles_needed)) - 1)
            t_scan_start = t0 + start_cycle * period
            t_scan_end = t0 + (start_cycle + 3) * period
            scan_step = max(1.0, period / 300.0)
            t_lo = t_scan_start
            t_hi = t_scan_end
            prev_t = t_scan_start
            prev_f = f_root(prev_t)
            curr_t = prev_t + scan_step
            while curr_t <= t_scan_end + period:
                curr_f = f_root(curr_t)
                if prev_f >= 0.0 and curr_f <= 0.0:
                    # Expand cleanly backward/forward across strictly decreasing local neighborhood
                    t_lo = max(t_scan_start, prev_t - 20.0)
                    t_hi = curr_t + 20.0
                    # Shrink if regen bump occurred inside +/-20s so f(t_lo) > 0 and f(t_hi) < 0 strictly
                    if f_root(t_lo) <= 0.0:
                        t_lo = prev_t
                    if f_root(t_hi) >= 0.0:
                        t_hi = curr_t
                    break
                prev_t, prev_f = curr_t, curr_f
                curr_t += scan_step
            bracket = (t_lo, t_hi)
            projected_cycles = cycles_needed

    ivt = check_ivt_bracket(f_root, bracket[0], bracket[1], target=0.0) if bracket else None

    # Construct guaranteed-contraction fixed-point map g(t) = t + alpha * f(t):
    # To satisfy |g'(t)| = |1 + alpha * f'(t)| < 1 even through hard-acceleration
    # drain spikes, bound alpha by the maximum local drain rate near the crossing
    # (0 < alpha * max_slope < 1.5 => g'(t) in (-0.5, 1)).
    avg_drain_rate = (drop_per_cycle / period) if drop_per_cycle > 1e-12 else 0.0
    max_seg_drain = avg_drain_rate
    for i in range(len(ts) - 1):
        seg_slope = -(socs[i + 1] - socs[i]) / (ts[i + 1] - ts[i])
        if seg_slope > max_seg_drain:
            max_seg_drain = seg_slope
    # Sample local slopes across the final bracket to get a tight, fast contraction factor
    local_max_drain = avg_drain_rate
    if bracket is not None and depletes:
        ba, bb = bracket
        for s_idx in range(21):
            t_s = ba + (bb - ba) * s_idx / 20.0
            sl = -dsoc_dt(t_s)
            if sl > local_max_drain:
                local_max_drain = sl
    ref_slope = max(avg_drain_rate, min(max_seg_drain, max(local_max_drain, avg_drain_rate)))
    alpha = (0.85 / ref_slope) if ref_slope > 1e-12 else 0.0

    def g_fixed_point(t_query: float) -> float:
        return float(t_query) + alpha * f_root(t_query)

    return {
        "soc_of_t": soc_of_t,
        "f": f_root,
        "df": dsoc_dt,
        "g": g_fixed_point,
        "alpha": alpha,
        "bracket": bracket,
        "ivt": ivt,
        "depletes": depletes,
        "projected": projected,
        "projected_cycles": projected_cycles,
        "drop_per_cycle_pct": drop_per_cycle,
        "period_sec": period,
        "reason": reason,
    }


def benchmark_soc_root_finders(
    t_series: Sequence[float],
    soc_series: Sequence[float],
    speed_kmh_series: Optional[Sequence[float]] = None,
    target_soc: float = 0.0,
    tol: float = 1e-6,
    max_iter: int = 100,
    allow_cycle_projection: bool = True,
) -> Dict[str, Any]:
    """Run Bisection, False Position, Newton-Raphson & Fixed-Point side-by-side on SoC(t)=target.

    Computes depletion timestamp (s), predicted distance range (km), iteration counts,
    final residuals, and agreement spread across all converging methods (Issue #32).
    """
    model = build_soc_callable(
        t_series=t_series,
        soc_series=soc_series,
        target_soc=target_soc,
        allow_cycle_projection=allow_cycle_projection,
    )
    a, b = model["bracket"]
    f = model["f"]
    df = model["df"]
    g = model["g"]
    x0 = 0.5 * (a + b)

    # Compute mean trip speed to map root timestamp -> predicted range (km)
    mean_speed_kmh = 0.0
    cycle_dist_km = 0.0
    if speed_kmh_series is not None and len(speed_kmh_series) == len(t_series):
        ts = [float(ti) for ti in t_series]
        vs = [float(vi) for vi in speed_kmh_series]
        dist_sec_kmh = sum(0.5 * (vs[i] + vs[i + 1]) * (ts[i + 1] - ts[i]) for i in range(len(ts) - 1))
        cycle_dist_km = dist_sec_kmh / 3600.0
        mean_speed_kmh = dist_sec_kmh / (ts[-1] - ts[0]) if ts[-1] > ts[0] else 0.0

    def _time_to_range_km(t_root: float) -> Optional[float]:
        if not math.isfinite(t_root) or speed_kmh_series is None:
            return None
        elapsed = max(0.0, t_root - float(t_series[0]))
        period = model["period_sec"]
        if period <= 0.0:
            return 0.0
        full_cycles = int(math.floor(elapsed / period))
        rem = elapsed - full_cycles * period
        # Integrate remaining partial cycle speed linearly
        ts = [float(ti) - float(t_series[0]) for ti in t_series]
        vs = [float(vi) for vi in speed_kmh_series]
        rem_dist = 0.0
        for i in range(len(ts) - 1):
            if ts[i] >= rem:
                break
            seg_end = min(ts[i + 1], rem)
            frac = (seg_end - ts[i]) / (ts[i + 1] - ts[i])
            v_end = vs[i] + frac * (vs[i + 1] - vs[i])
            rem_dist += 0.5 * (vs[i] + v_end) * (seg_end - ts[i]) / 3600.0
        return full_cycles * cycle_dist_km + rem_dist

    if not model["depletes"]:
        empty_res = {
            name: RootResult(
                method=name,
                root=math.nan,
                f_root=math.nan,
                iterations=0,
                converged=False,
                message=model["reason"],
                warning=model["reason"],
            )
            for name in ("bisection", "false_position", "newton_raphson", "fixed_point")
        }
        return {
            "target_soc": float(target_soc),
            "model": model,
            "ivt": model["ivt"],
            "results": empty_res,
            "summary_rows": [],
            "consensus_time_sec": None,
            "consensus_range_km": None,
            "max_agreement_spread_sec": None,
            "mean_speed_kmh": mean_speed_kmh,
        }

    # For Newton-Raphson on projected piecewise SoC, use linear average slope fallback if local slope == 0
    res_bis = bisection(f, a, b, tol=tol, max_iter=max_iter)
    res_fp = false_position(f, a, b, tol=tol, max_iter=max_iter)
    res_nr = newton_raphson(f, df=df, x0=x0, tol=tol, max_iter=max_iter)
    res_fix = fixed_point(g, x0=x0, tol=tol, max_iter=max_iter)

    results = {
        "bisection": res_bis,
        "false_position": res_fp,
        "newton_raphson": res_nr,
        "fixed_point": res_fix,
    }

    labels = {
        "bisection": "Bisection (Lab 4)",
        "false_position": "False Position (Lab 4)",
        "newton_raphson": "Newton-Raphson (Lab 5)",
        "fixed_point": "Fixed-Point (Lab 5)",
    }

    summary_rows: List[Dict[str, Any]] = []
    converged_roots: List[float] = []
    for key, res in results.items():
        rng_km = _time_to_range_km(res.root) if res.converged else None
        if res.converged and math.isfinite(res.root):
            converged_roots.append(res.root)
        summary_rows.append(
            {
                "method_key": key,
                "method": labels[key],
                "converged": res.converged,
                "root_time_sec": res.root if res.converged else None,
                "root_time_min": (res.root / 60.0) if res.converged else None,
                "predicted_range_km": rng_km,
                "iterations": res.iterations,
                "final_residual": abs(res.f_root) if math.isfinite(res.f_root) else None,
                "warning": res.warning,
            }
        )

    consensus_t = (
        res_nr.root
        if res_nr.converged
        else (res_bis.root if res_bis.converged else (converged_roots[0] if converged_roots else None))
    )
    consensus_range = _time_to_range_km(consensus_t) if consensus_t is not None else None
    spread = (max(converged_roots) - min(converged_roots)) if len(converged_roots) >= 2 else 0.0

    return {
        "target_soc": float(target_soc),
        "model": model,
        "ivt": model["ivt"],
        "results": results,
        "summary_rows": summary_rows,
        "consensus_time_sec": consensus_t,
        "consensus_range_km": consensus_range,
        "max_agreement_spread_sec": spread,
        "mean_speed_kmh": mean_speed_kmh,
    }
