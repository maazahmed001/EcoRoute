"""Shared typed result dataclasses for the EcoRoute numerical engine.

This module has zero dependencies on UI, database, or physics layers so that
``ecoroute_core`` remains a pure, independently testable numerical package.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class InterpolationResult:
    """Structured output for Labs 6-7 interpolation routines."""

    method: str
    query_x: Any  # float or List[float]
    value: Any  # float or List[float]
    difference_table: Optional[List[List[float]]] = None
    basis_weights: Optional[List[float]] = None
    window_nodes_x: Optional[List[float]] = None
    window_nodes_y: Optional[List[float]] = None
    u_param: Optional[float] = None
    step_h: Optional[float] = None
    window_size: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DifferentiationResult:
    """Structured output for Lab 8 numerical differentiation routines."""

    method: str
    order: int
    step_h: float
    t: List[float]
    values: List[float]  # derivative values (e.g., dv/dt in m/s^2)
    methods_used: List[str] = field(default_factory=list)
    hard_accel_indices: List[int] = field(default_factory=list)
    regen_brake_indices: List[int] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IntegrationResult:
    """Structured output for Labs 9-10 numerical integration routines."""

    method: str
    value: float
    num_intervals: int
    step_h: Optional[float] = None
    fallback_used: bool = False
    sub_rules: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RootResult:
    """Structured output for Labs 4-5 root-finding routines."""

    method: str
    root: float
    f_root: float
    iterations: int
    converged: bool
    history: List[Dict[str, float]] = field(default_factory=list)
    message: str = ""
    warning: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def residual(self) -> float:
        """Return absolute function residual |f(root)|."""
        return abs(self.f_root)


@dataclass
class ErrorPropagationResult:
    """Structured output for Lab 2 uncertainty propagation operations."""

    operation: str
    value: float
    uncertainty: float
    relative_error_pct: float
    lower_bound: float
    upper_bound: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RangeUncertaintyResult:
    """Structured output for EV sensor uncertainty propagated to range bounds (FR-12.2)."""

    nominal_range_km: float
    delta_range_km: float
    range_low_km: float
    range_high_km: float
    relative_uncertainty_pct: float
    energy_nominal_kwh: float
    energy_uncertainty_kwh: float
    speed_rel_pct: float
    voltage_rel_pct: float
    capacity_rel_pct: float
    speed_variance_share_pct: float
    voltage_variance_share_pct: float
    capacity_variance_share_pct: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EVTResult:
    """Structured output for Lab 3 Extreme Value Theorem analysis."""

    interval: Tuple[float, float]
    min_x: float
    min_value: float
    max_x: float
    max_value: float
    critical_points: List[Tuple[float, float]] = field(default_factory=list)
    endpoint_values: Tuple[float, float] = (0.0, 0.0)
    sample_x: List[float] = field(default_factory=list)
    sample_y: List[float] = field(default_factory=list)
    expression_str: str = ""
    derivative_str: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IVTResult:
    """Structured output for Lab 3 Intermediate Value Theorem verification."""

    interval: Tuple[float, float]
    target: float
    f_a: float
    f_b: float
    g_a: float
    g_b: float
    root_guaranteed: bool
    exact_endpoint_root: Optional[float] = None
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MVTResult:
    """Structured output for Lab 3 Mean Value Theorem analysis."""

    interval: Tuple[float, float]
    f_a: float
    f_b: float
    secant_slope: float
    c_points: List[float] = field(default_factory=list)
    c_values: List[float] = field(default_factory=list)
    sample_x: List[float] = field(default_factory=list)
    sample_y: List[float] = field(default_factory=list)
    expression_str: str = ""
    derivative_str: str = ""
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ODEResult:
    """Structured output for Labs 11-12 ODE solvers."""

    method: str
    t: List[float]
    y: List[float]
    step_h: float
    num_steps: int
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OptimizationResult:
    """Structured output for Lab 13 Golden Section Search."""

    method: str
    x_opt: float
    f_opt: float
    iterations: int
    converged: bool
    history: List[Dict[str, float]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LUResult:
    """Structured output for Lab 14 LU Decomposition solvers."""

    method: str
    L: List[List[float]]
    U: List[List[float]]
    x: Optional[List[float]] = None
    determinant: Optional[float] = None
    inverse: Optional[List[List[float]]] = None
    residual_norm: Optional[float] = None
    permutation: Optional[Tuple[int, ...]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
