"""From-scratch error analysis and uncertainty propagation suite (GSL-321 Lab 2).

Implements SRS FR-12.1, FR-12.2, and Issue #38:
- Absolute error and relative error (%) metrics with zero-value guards.
- Uncertainty propagation for addition/subtraction, multiplication/division, power,
  and cuboid geometry (reproducing Lab 2 manual exercises).
- EV sensor tolerance propagation (+/-dv speed, +/-dV pack voltage, +/-dE battery
  capacity) into final energy and range confidence intervals (Range +/- Delta_Range).
- Scaled integer-arithmetic custom_integer_sqrt vs IEEE-754 math.sqrt rounding study.
- Taylor series truncation error analyzer (arctan/pi & exp series).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from ecoroute_core.types import ErrorPropagationResult, RangeUncertaintyResult


def _ensure_finite(value: float, name: str) -> float:
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {value}.")
    return val


def _ensure_non_negative(value: float, name: str) -> float:
    val = _ensure_finite(value, name)
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0, got {val}.")
    return val


# ======================================================================
# Fundamental Error Metrics (FR-12.1)
# ======================================================================


def absolute_error(true_val: float, approx_val: float) -> float:
    """Compute absolute error |x_true - x_approx|."""
    t = _ensure_finite(true_val, "true_val")
    a = _ensure_finite(approx_val, "approx_val")
    return abs(t - a)


def relative_error(true_val: float, approx_val: float) -> float:
    """Compute fractional relative error |x_true - x_approx| / |x_true|.

    Raises:
        ValueError: If ``true_val == 0``.
    """
    t = _ensure_finite(true_val, "true_val")
    a = _ensure_finite(approx_val, "approx_val")
    if t == 0.0:
        raise ValueError("Relative error is undefined when true_val == 0.")
    return abs(t - a) / abs(t)


def relative_error_pct(true_val: float, approx_val: float) -> float:
    """Compute percentage relative error (|x_true - x_approx| / |x_true|) * 100%."""
    return 100.0 * relative_error(true_val, approx_val)


# ======================================================================
# Uncertainty Propagation Rules (Lab 2 / SRS Section 3.3)
# ======================================================================


def propagate_add_sub(
    a: float,
    da: float,
    b: float,
    db: float,
    operation: str = "add",
) -> ErrorPropagationResult:
    """Propagate independent uncertainties through addition or subtraction.

    Formula:
        R = a +/- b
        Delta_R = sqrt(da^2 + db^2)
    """
    a_f = _ensure_finite(a, "a")
    b_f = _ensure_finite(b, "b")
    da_f = _ensure_non_negative(da, "da")
    db_f = _ensure_non_negative(db, "db")

    op = operation.strip().lower()
    if op in {"add", "+", "plus"}:
        res = a_f + b_f
        op_name = "add"
    elif op in {"sub", "subtract", "-", "minus"}:
        res = a_f - b_f
        op_name = "sub"
    else:
        raise ValueError(f"Unsupported operation '{operation}'. Use 'add' or 'sub'.")

    delta = math.hypot(da_f, db_f)
    rel_pct = (100.0 * delta / abs(res)) if abs(res) > 1e-15 else math.inf
    return ErrorPropagationResult(
        operation=op_name,
        value=res,
        uncertainty=delta,
        relative_error_pct=rel_pct,
        lower_bound=res - delta,
        upper_bound=res + delta,
        metadata={"a": a_f, "da": da_f, "b": b_f, "db": db_f},
    )


def propagate_mul_div(
    a: float,
    da: float,
    b: float,
    db: float,
    operation: str = "mul",
) -> ErrorPropagationResult:
    """Propagate independent uncertainties through multiplication or division.

    Formula:
        R = a * b  or  a / b
        Delta_R = |R| * sqrt((da / a)^2 + (db / b)^2)
    """
    a_f = _ensure_finite(a, "a")
    b_f = _ensure_finite(b, "b")
    da_f = _ensure_non_negative(da, "da")
    db_f = _ensure_non_negative(db, "db")

    op = operation.strip().lower()
    if op in {"mul", "multiply", "*"}:
        res = a_f * b_f
        op_name = "mul"
    elif op in {"div", "divide", "/"}:
        if abs(b_f) <= 1e-15:
            raise ValueError("Division uncertainty propagation requires b != 0.")
        res = a_f / b_f
        op_name = "div"
    else:
        raise ValueError(f"Unsupported operation '{operation}'. Use 'mul' or 'div'.")

    if abs(a_f) <= 1e-15 or abs(b_f) <= 1e-15:
        if op_name == "mul":
            # Exact first-order fallback when a or b is zero: d(ab) = sqrt((b*da)^2 + (a*db)^2)
            delta = math.hypot(b_f * da_f, a_f * db_f)
        else:
            # a == 0, b != 0 -> d(a/b) = da / |b|
            delta = da_f / abs(b_f)
        rel_pct = math.inf if delta > 0.0 else 0.0
    else:
        rel_frac = math.hypot(da_f / abs(a_f), db_f / abs(b_f))
        delta = abs(res) * rel_frac
        rel_pct = 100.0 * rel_frac

    return ErrorPropagationResult(
        operation=op_name,
        value=res,
        uncertainty=delta,
        relative_error_pct=rel_pct,
        lower_bound=res - delta,
        upper_bound=res + delta,
        metadata={"a": a_f, "da": da_f, "b": b_f, "db": db_f},
    )


def propagate_power(a: float, da: float, exponent: float) -> ErrorPropagationResult:
    """Propagate uncertainty through R = a^p: Delta_R = |R| * |p| * (da / |a|)."""
    a_f = _ensure_finite(a, "a")
    da_f = _ensure_non_negative(da, "da")
    p_f = _ensure_finite(exponent, "exponent")
    if a_f == 0.0 and p_f <= 0.0:
        raise ValueError("Cannot evaluate 0^p for p <= 0.")
    if a_f < 0.0 and not float(p_f).is_integer():
        raise ValueError("Fractional exponent requires a >= 0.")

    res = a_f**p_f
    if abs(a_f) <= 1e-15:
        delta = da_f if math.isclose(p_f, 1.0) else 0.0
        rel_pct = math.inf if delta > 0.0 else 0.0
    else:
        rel_frac = abs(p_f) * (da_f / abs(a_f))
        delta = abs(res) * rel_frac
        rel_pct = 100.0 * rel_frac

    return ErrorPropagationResult(
        operation=f"power({p_f:g})",
        value=res,
        uncertainty=delta,
        relative_error_pct=rel_pct,
        lower_bound=res - delta,
        upper_bound=res + delta,
        metadata={"a": a_f, "da": da_f, "exponent": p_f},
    )


def propagate_cuboid(
    length: float,
    d_length: float,
    width: float,
    d_width: float,
    height: float,
    d_height: float,
) -> Dict[str, ErrorPropagationResult]:
    """Propagate measurement uncertainties into Cuboid Volume & Surface Area (Lab 2 benchmark)."""
    l_f, dl_f = _ensure_finite(length, "length"), _ensure_non_negative(d_length, "d_length")
    w_f, dw_f = _ensure_finite(width, "width"), _ensure_non_negative(d_width, "d_width")
    h_f, dh_f = _ensure_finite(height, "height"), _ensure_non_negative(d_height, "d_height")
    if l_f <= 0.0 or w_f <= 0.0 or h_f <= 0.0:
        raise ValueError("Cuboid dimensions must all be positive.")

    lw = propagate_mul_div(l_f, dl_f, w_f, dw_f, "mul")
    vol = propagate_mul_div(lw.value, lw.uncertainty, h_f, dh_f, "mul")

    # Surface area S = 2*(lw + lh + wh) using direct partial derivatives:
    # dS/dL = 2(W+H), dS/dW = 2(L+H), dS/dH = 2(L+W)
    surface_area = 2.0 * (l_f * w_f + l_f * h_f + w_f * h_f)
    ds_dl = 2.0 * (w_f + h_f)
    ds_dw = 2.0 * (l_f + h_f)
    ds_dh = 2.0 * (l_f + w_f)
    d_sa = math.sqrt((ds_dl * dl_f) ** 2 + (ds_dw * dw_f) ** 2 + (ds_dh * dh_f) ** 2)
    sa_rel = 100.0 * d_sa / surface_area
    sa_res = ErrorPropagationResult(
        operation="cuboid_surface_area",
        value=surface_area,
        uncertainty=d_sa,
        relative_error_pct=sa_rel,
        lower_bound=surface_area - d_sa,
        upper_bound=surface_area + d_sa,
    )
    return {"volume": vol, "surface_area": sa_res}


# ======================================================================
# EV Sensor Uncertainty -> Range Confidence Bounds (FR-12.2)
# ======================================================================


def propagate_ev_range_uncertainty(
    distance_km: float,
    net_energy_kwh: float,
    battery_capacity_kwh: float,
    mean_speed_kmh: float,
    pack_voltage_v: float = 350.0,
    dv_kmh: float = 1.0,
    dV_volt: float = 2.0,
    dE_kwh: float = 0.5,
    initial_soc_pct: float = 100.0,
) -> RangeUncertaintyResult:
    """Propagate EV speed, pack-voltage, and battery-capacity tolerances into range bounds.

    Physical relationship:
        Nominal remaining range R = (E_usable) * (D / E_trip)
    where:
        - Distance D scales linearly with measured vehicle speed v -> rel_v = dv / v_mean
        - Measured electrical trip energy E_trip = integral(V * I dt) inherits pack voltage
          sensor relative uncertainty -> rel_V = dV / V_pack
        - Usable pack energy E_usable = (SoC_0 / 100) * E_cap inherits capacity tolerance
          -> rel_E = dE / E_cap
    Combining independent relative uncertainties in quadrature (Lab 2 mul/div rule):
        rel_R = sqrt(rel_v^2 + rel_V^2 + rel_E^2)
        Delta_R = R * rel_R
    """
    dist = _ensure_finite(distance_km, "distance_km")
    energy = _ensure_finite(net_energy_kwh, "net_energy_kwh")
    cap = _ensure_finite(battery_capacity_kwh, "battery_capacity_kwh")
    v_mean = _ensure_finite(mean_speed_kmh, "mean_speed_kmh")
    v_pack = _ensure_finite(pack_voltage_v, "pack_voltage_v")
    dv = _ensure_non_negative(dv_kmh, "dv_kmh")
    dV = _ensure_non_negative(dV_volt, "dV_volt")
    dE = _ensure_non_negative(dE_kwh, "dE_kwh")
    soc0 = _ensure_finite(initial_soc_pct, "initial_soc_pct")

    if dist <= 0.0:
        raise ValueError(f"distance_km must be > 0, got {dist}.")
    if energy <= 0.0:
        raise ValueError(
            f"net_energy_kwh must be > 0 to compute range uncertainty (got {energy})."
        )
    if cap <= 0.0:
        raise ValueError(f"battery_capacity_kwh must be > 0, got {cap}.")
    if v_mean <= 0.0:
        raise ValueError(f"mean_speed_kmh must be > 0, got {v_mean}.")
    if v_pack <= 0.0:
        raise ValueError(f"pack_voltage_v must be > 0, got {v_pack}.")
    if not (0.0 < soc0 <= 100.0):
        raise ValueError(f"initial_soc_pct must be in (0, 100], got {soc0}.")

    usable_kwh = cap * (soc0 / 100.0)
    nominal_range = usable_kwh * (dist / energy)

    rel_v = dv / v_mean
    rel_V = dV / v_pack
    rel_E = dE / cap

    total_var = rel_v**2 + rel_V**2 + rel_E**2
    rel_total = math.sqrt(total_var)
    delta_range = nominal_range * rel_total

    # Energy uncertainty combines voltage & speed-correlated load uncertainty
    energy_delta = energy * rel_V

    if total_var > 0.0:
        v_share = 100.0 * (rel_v**2) / total_var
        V_share = 100.0 * (rel_V**2) / total_var
        E_share = 100.0 * (rel_E**2) / total_var
    else:
        v_share = V_share = E_share = 0.0

    return RangeUncertaintyResult(
        nominal_range_km=nominal_range,
        delta_range_km=delta_range,
        range_low_km=max(0.0, nominal_range - delta_range),
        range_high_km=nominal_range + delta_range,
        relative_uncertainty_pct=100.0 * rel_total,
        energy_nominal_kwh=energy,
        energy_uncertainty_kwh=energy_delta,
        speed_rel_pct=100.0 * rel_v,
        voltage_rel_pct=100.0 * rel_V,
        capacity_rel_pct=100.0 * rel_E,
        speed_variance_share_pct=v_share,
        voltage_variance_share_pct=V_share,
        capacity_variance_share_pct=E_share,
        metadata={
            "usable_kwh": usable_kwh,
            "wh_per_km": (energy * 1000.0) / dist,
            "dv_kmh": dv,
            "dV_volt": dV,
            "dE_kwh": dE,
            "pack_voltage_v": v_pack,
            "mean_speed_kmh": v_mean,
        },
    )


# ======================================================================
# Round-Off Error Study: Integer Arithmetic Sqrt vs IEEE-754 math.sqrt
# ======================================================================


def custom_integer_sqrt(value: float, precision_digits: int = 6) -> float:
    """Compute sqrt(value) using scaled pure-integer arithmetic (Lab 2 round-off study).

    Scales ``value`` by ``10^(2 * precision_digits)`` and finds the floor integer
    square root via exact integer binary search (no ``math.sqrt`` or ``** 0.5``),
    truncating at ``precision_digits`` decimal places to expose deterministic
    digit-truncation vs IEEE-754 binary floating-point rounding differences.
    """
    val = _ensure_non_negative(value, "value")
    digits = int(precision_digits)
    if not (0 <= digits <= 12):
        raise ValueError(f"precision_digits must be in [0, 12], got {digits}.")
    if val == 0.0:
        return 0.0

    scale = 10**digits
    # Round scaled radicand to nearest integer for pure-integer binary search
    scaled_radicand = int(round(val * (scale * scale)))
    if scaled_radicand == 0:
        return 0.0

    lo = 0
    hi = scaled_radicand
    if hi < 1:
        hi = 1
    while lo <= hi:
        mid = (lo + hi) // 2
        sq = mid * mid
        if sq == scaled_radicand:
            lo = mid + 1
            break
        if sq < scaled_radicand:
            lo = mid + 1
        else:
            hi = mid - 1
    int_root = lo - 1
    return int_root / scale


def compare_sqrt_rounding_error(
    values: Sequence[float] = (2.0, 3.0, 5.0, 7.0, 10.0, 29.0, 60.5, 137.0),
    precision_digits: int = 4,
) -> List[Dict[str, float]]:
    """Compare scaled integer-arithmetic sqrt against IEEE-754 ``math.sqrt`` (Lab 2)."""
    rows: List[Dict[str, float]] = []
    for x in values:
        x_f = _ensure_non_negative(x, "value")
        true_val = math.sqrt(x_f)
        approx_val = custom_integer_sqrt(x_f, precision_digits=precision_digits)
        abs_err = absolute_error(true_val, approx_val)
        rel_pct = relative_error_pct(true_val, approx_val) if true_val != 0.0 else 0.0
        rows.append(
            {
                "x": x_f,
                "math_sqrt": true_val,
                "custom_int_sqrt": approx_val,
                "abs_error": abs_err,
                "rel_error_pct": rel_pct,
                "precision_digits": float(precision_digits),
            }
        )
    return rows


# ======================================================================
# Truncation Error Study: Taylor Series (pi via arctan & exp(x))
# ======================================================================


def taylor_truncation_study(
    series: str = "pi_arctan",
    x: float = 1.0,
    max_terms: int = 20,
) -> Dict[str, Any]:
    """Evaluate Taylor series partial sums and truncation error decay (Lab 2).

    Supported series:
    - ``"pi_arctan"``: Leibniz arctan(1) series ``pi = 4 * sum_{k=0}^{N-1} (-1)^k / (2k + 1)``
    - ``"pi_machin"``: Fast-converging Machin arctan formula
      ``pi = 16 * arctan(1/5) - 4 * arctan(1/239)``
    - ``"exp"``: Exponential Maclaurin series ``exp(x) = sum_{k=0}^{N-1} x^k / k!``
    """
    n_terms = int(max_terms)
    if n_terms < 1 or n_terms > 500:
        raise ValueError(f"max_terms must be in [1, 500], got {max_terms}.")

    mode = series.strip().lower()
    rows: List[Dict[str, float]] = []

    if mode in {"pi_arctan", "pi", "arctan", "leibniz"}:
        exact = math.pi
        partial = 0.0
        label = "Leibniz arctan(1) Series for pi"
        formula_latex = r"\pi \approx 4 \sum_{k=0}^{N-1} \frac{(-1)^k}{2k + 1}"
        for k in range(n_terms):
            term = 4.0 * ((-1.0) ** k) / (2.0 * k + 1.0)
            partial += term
            abs_err = abs(exact - partial)
            rel_pct = 100.0 * abs_err / abs(exact)
            rows.append(
                {
                    "terms": float(k + 1),
                    "term_value": term,
                    "partial_sum": partial,
                    "exact": exact,
                    "abs_error": abs_err,
                    "rel_error_pct": rel_pct,
                }
            )
    elif mode in {"pi_machin", "machin"}:
        exact = math.pi
        partial = 0.0
        label = "Machin arctan Series for pi"
        formula_latex = (
            r"\pi \approx \sum_{k=0}^{N-1} \frac{(-1)^k}{2k+1}"
            r"\left(\frac{16}{5^{2k+1}} - \frac{4}{239^{2k+1}}\right)"
        )
        for k in range(n_terms):
            p = 2 * k + 1
            sign = 1.0 if (k % 2 == 0) else -1.0
            term = sign * (16.0 / (5.0**p) - 4.0 / (239.0**p)) / p
            partial += term
            abs_err = abs(exact - partial)
            rel_pct = 100.0 * abs_err / abs(exact)
            rows.append(
                {
                    "terms": float(k + 1),
                    "term_value": term,
                    "partial_sum": partial,
                    "exact": exact,
                    "abs_error": abs_err,
                    "rel_error_pct": rel_pct,
                }
            )
    elif mode in {"exp", "exponential", "e^x"}:
        x_f = _ensure_finite(x, "x")
        if abs(x_f) > 50.0:
            raise ValueError(f"|x| must be <= 50 for stable exp Taylor study, got {x_f}.")
        exact = math.exp(x_f)
        partial = 0.0
        fact = 1.0
        x_pow = 1.0
        label = f"Maclaurin Series for exp({x_f:g})"
        formula_latex = r"e^x \approx \sum_{k=0}^{N-1} \frac{x^k}{k!}"
        for k in range(n_terms):
            if k > 0:
                fact *= k
                x_pow *= x_f
            term = x_pow / fact
            partial += term
            abs_err = abs(exact - partial)
            rel_pct = 100.0 * abs_err / abs(exact)
            rows.append(
                {
                    "terms": float(k + 1),
                    "term_value": term,
                    "partial_sum": partial,
                    "exact": exact,
                    "abs_error": abs_err,
                    "rel_error_pct": rel_pct,
                }
            )
    else:
        raise ValueError(
            f"Unsupported series '{series}'. Choose 'pi_arctan', 'pi_machin', or 'exp'."
        )

    return {
        "series": mode,
        "label": label,
        "formula_latex": formula_latex,
        "exact": exact,
        "rows": rows,
        "final_approx": rows[-1]["partial_sum"],
        "final_abs_error": rows[-1]["abs_error"],
        "final_rel_error_pct": rows[-1]["rel_error_pct"],
    }
