"""EcoRoute pure from-scratch numerical analysis package (GSL-321 Labs 2-14)."""

from ecoroute_core.differentiation import (
    DEFAULT_HARD_ACCEL_MS2,
    DEFAULT_REGEN_BRAKE_MS2,
    detect_acceleration_events,
    differentiate_series,
    newton_backward_diff,
    newton_forward_diff,
)
from ecoroute_core.integration import (
    compare_integration_methods,
    compute_trip_energy_metrics,
    simpson_one_third,
    simpson_three_eighth,
    trapezoidal,
    trapezoidal_unequal,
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
from ecoroute_core.types import (
    DifferentiationResult,
    IntegrationResult,
    InterpolationResult,
    LUResult,
    ODEResult,
    OptimizationResult,
    RootResult,
)

__all__ = [
    # Types
    "InterpolationResult",
    "DifferentiationResult",
    "IntegrationResult",
    "RootResult",
    "ODEResult",
    "OptimizationResult",
    "LUResult",
    # Labs 6-7: Interpolation
    "forward_difference_table",
    "backward_difference_table",
    "divided_difference_table",
    "newton_forward",
    "newton_backward",
    "newton_divided_diff",
    "lagrange_interpolate",
    "resample_uniform",
    "compare_windowed_vs_global",
    # Lab 8: Differentiation
    "DEFAULT_HARD_ACCEL_MS2",
    "DEFAULT_REGEN_BRAKE_MS2",
    "newton_forward_diff",
    "newton_backward_diff",
    "differentiate_series",
    "detect_acceleration_events",
    # Labs 9-10: Integration
    "trapezoidal",
    "simpson_one_third",
    "simpson_three_eighth",
    "trapezoidal_unequal",
    "compute_trip_energy_metrics",
    "compare_integration_methods",
]
