"""Multi-cell EV battery pack passive balancing Kirchhoff network model (GSL-321 Lab 14).

Implements SRS Section 3.3, FR-11.1 - FR-11.4, and Issue #35:
- Configurable n-cell EV battery pack (2 <= n <= 8) with cell open-circuit voltages V_i,
  internal resistances R_i (Ohm), and inter-cell balancing resistances R_b (Ohm).
- Assembles symmetric tridiagonal nodal conductance system G * V_node = I_src:
      G_ii = 1/R_i + (1/R_{b,i-1} if i > 0 else 0) + (1/R_{b,i} if i < n-1 else 0)
      G_{i,i+1} = G_{i+1,i} = -1/R_{b,i}
      I_src,i = V_i / R_i
- Strictly diagonally dominant (guaranteed invertible) for all positive resistances.
- Computes inter-cell balancing currents I_b,i = (V_node,i - V_node,i+1) / R_b,i,
  cell terminal currents, balancing resistor thermal dissipation (W), and custom
  n x n matrix solving for arbitrary Lab 14 linear systems.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple, Union

from ecoroute_core.linalg_lu import SingularityError, lu_solve_system
from ecoroute_core.types import LUResult

MIN_PACK_CELLS = 2
MAX_PACK_CELLS = 8


@dataclass(frozen=True)
class BatteryPackSpec:
    """Configuration for an n-cell passive resistor balancing EV battery module."""

    cell_voltages_v: Tuple[float, ...]
    internal_resistances_ohm: Tuple[float, ...]
    balancing_resistances_ohm: Tuple[float, ...]
    label: str = "Custom EV Pack"

    def __post_init__(self) -> None:
        n = len(self.cell_voltages_v)
        if not (MIN_PACK_CELLS <= n <= MAX_PACK_CELLS):
            raise ValueError(
                f"Battery pack must have between {MIN_PACK_CELLS} and {MAX_PACK_CELLS} cells, got {n}."
            )
        if len(self.internal_resistances_ohm) != n:
            raise ValueError(
                f"internal_resistances_ohm must have length {n}, got {len(self.internal_resistances_ohm)}."
            )
        if len(self.balancing_resistances_ohm) != n - 1:
            raise ValueError(
                f"balancing_resistances_ohm must have length {n - 1}, got {len(self.balancing_resistances_ohm)}."
            )
        for i, v in enumerate(self.cell_voltages_v):
            if not math.isfinite(v) or v <= 0.0:
                raise ValueError(f"Cell {i + 1} voltage must be finite and > 0 V, got {v}.")
        for i, r in enumerate(self.internal_resistances_ohm):
            if not math.isfinite(r) or r <= 0.0:
                raise ValueError(f"Cell {i + 1} internal resistance must be finite and > 0 Ohm, got {r}.")
        for i, rb in enumerate(self.balancing_resistances_ohm):
            if not math.isfinite(rb) or rb <= 0.0:
                raise ValueError(f"Balancing resistor {i + 1} must be finite and > 0 Ohm, got {rb}.")

    @property
    def num_cells(self) -> int:
        return len(self.cell_voltages_v)


@dataclass
class BatteryPackSolution:
    """Complete solved nodal voltages, balancing currents, losses, and LU diagnostics."""

    spec: BatteryPackSpec
    conductance_matrix_g: List[List[float]]
    source_vector_i: List[float]
    lu_result: LUResult
    node_voltages_v: List[float]
    balancing_currents_a: List[float]
    balancing_power_w: List[float]
    cell_currents_a: List[float]
    internal_power_loss_w: List[float]
    total_balancing_power_w: float
    total_internal_loss_w: float
    total_thermal_loss_w: float
    ocv_spread_v: float
    node_voltage_spread_v: float
    is_diagonally_dominant: bool
    metadata: Dict[str, Any] = field(default_factory=dict)


PACK_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "imbalanced_4cell": {
        "label": "4-Cell Imbalanced Aging Pack",
        "description": "Typical field-aged lithium-ion module with 0.24 V cell-to-cell spread.",
        "cell_voltages_v": [4.18, 4.06, 3.94, 4.10],
        "internal_resistances_ohm": [0.032, 0.040, 0.055, 0.036],
        "balancing_resistances_ohm": [2.0, 2.0, 2.0],
    },
    "weak_cell_fault_5cell": {
        "label": "5-Cell Weak Cell #3 Fault",
        "description": "High internal impedance on Cell 3 simulating degraded cathode resistance.",
        "cell_voltages_v": [4.15, 4.12, 3.72, 4.11, 4.14],
        "internal_resistances_ohm": [0.030, 0.032, 0.120, 0.031, 0.030],
        "balancing_resistances_ohm": [1.5, 1.5, 1.5, 1.5],
    },
    "thermal_gradient_6cell": {
        "label": "6-Cell Thermal Gradient Module",
        "description": "Center cells run warmer (lower internal resistance, higher self-discharge).",
        "cell_voltages_v": [4.16, 4.08, 3.98, 3.96, 4.09, 4.17],
        "internal_resistances_ohm": [0.035, 0.030, 0.025, 0.026, 0.031, 0.036],
        "balancing_resistances_ohm": [2.5, 2.5, 2.5, 2.5, 2.5],
    },
    "high_voltage_8cell": {
        "label": "8-Cell Full Balancing Module (Max n=8)",
        "description": "8-cell module demonstrating tridiagonal 8x8 LU efficiency and current distribution.",
        "cell_voltages_v": [4.20, 4.15, 4.08, 3.95, 3.92, 4.05, 4.13, 4.19],
        "internal_resistances_ohm": [0.028, 0.030, 0.034, 0.048, 0.050, 0.035, 0.031, 0.029],
        "balancing_resistances_ohm": [2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0],
    },
}


def is_strictly_diagonally_dominant(A: Sequence[Sequence[float]]) -> bool:
    """Return True if |A_ii| > sum_{j != i} |A_ij| holds for every row i."""
    n = len(A)
    if n == 0:
        return False
    for i in range(n):
        diag = abs(float(A[i][i]))
        off_diag = sum(abs(float(A[i][j])) for j in range(n) if j != i)
        if diag <= off_diag:
            return False
    return True


def make_pack_spec(
    cell_voltages_v: Sequence[float],
    internal_resistances_ohm: Union[float, Sequence[float]],
    balancing_resistances_ohm: Union[float, Sequence[float]],
    label: str = "Custom EV Pack",
) -> BatteryPackSpec:
    """Build a validated BatteryPackSpec, accepting scalar or per-cell/link resistances."""
    v_tuple = tuple(float(v) for v in cell_voltages_v)
    n = len(v_tuple)
    if isinstance(internal_resistances_ohm, (int, float)):
        r_tuple = tuple(float(internal_resistances_ohm) for _ in range(n))
    else:
        r_tuple = tuple(float(r) for r in internal_resistances_ohm)

    if isinstance(balancing_resistances_ohm, (int, float)):
        rb_tuple = tuple(float(balancing_resistances_ohm) for _ in range(max(0, n - 1)))
    else:
        rb_tuple = tuple(float(rb) for rb in balancing_resistances_ohm)

    return BatteryPackSpec(
        cell_voltages_v=v_tuple,
        internal_resistances_ohm=r_tuple,
        balancing_resistances_ohm=rb_tuple,
        label=label,
    )


def assemble_balancing_network(
    cell_voltages_v: Sequence[float],
    internal_resistances_ohm: Union[float, Sequence[float]],
    balancing_resistances_ohm: Union[float, Sequence[float]],
) -> Tuple[List[List[float]], List[float], BatteryPackSpec]:
    """Assemble symmetric tridiagonal Kirchhoff conductance system G * V_node = I_src (SRS 3.3)."""
    spec = make_pack_spec(
        cell_voltages_v=cell_voltages_v,
        internal_resistances_ohm=internal_resistances_ohm,
        balancing_resistances_ohm=balancing_resistances_ohm,
    )
    n = spec.num_cells
    G = [[0.0] * n for _ in range(n)]
    I_src = [0.0] * n

    for i in range(n):
        g_self = 1.0 / spec.internal_resistances_ohm[i]
        diag = g_self
        if i > 0:
            g_left = 1.0 / spec.balancing_resistances_ohm[i - 1]
            diag += g_left
            G[i][i - 1] = -g_left
        if i < n - 1:
            g_right = 1.0 / spec.balancing_resistances_ohm[i]
            diag += g_right
            G[i][i + 1] = -g_right
        G[i][i] = diag
        I_src[i] = spec.cell_voltages_v[i] * g_self

    return G, I_src, spec


def solve_battery_pack(
    spec: BatteryPackSpec,
    method: str = "doolittle",
    compute_inverse: bool = True,
) -> BatteryPackSolution:
    """Assemble and solve the n-cell EV balancing circuit via Doolittle or Crout LU."""
    G, I_src, validated = assemble_balancing_network(
        spec.cell_voltages_v,
        spec.internal_resistances_ohm,
        spec.balancing_resistances_ohm,
    )
    lu_res = lu_solve_system(G, I_src, method=method, compute_inverse=compute_inverse)
    assert lu_res.x is not None
    v_node = list(lu_res.x)

    n = validated.num_cells
    i_bal: List[float] = []
    p_bal: List[float] = []
    for i in range(n - 1):
        rb = validated.balancing_resistances_ohm[i]
        ib = (v_node[i] - v_node[i + 1]) / rb
        i_bal.append(ib)
        p_bal.append(ib * ib * rb)

    i_cell: List[float] = []
    p_int: List[float] = []
    for i in range(n):
        ri = validated.internal_resistances_ohm[i]
        ic = (validated.cell_voltages_v[i] - v_node[i]) / ri
        i_cell.append(ic)
        p_int.append(ic * ic * ri)

    tot_bal = sum(p_bal)
    tot_int = sum(p_int)
    ocv_spread = max(validated.cell_voltages_v) - min(validated.cell_voltages_v)
    node_spread = max(v_node) - min(v_node)

    return BatteryPackSolution(
        spec=validated,
        conductance_matrix_g=G,
        source_vector_i=I_src,
        lu_result=lu_res,
        node_voltages_v=v_node,
        balancing_currents_a=i_bal,
        balancing_power_w=p_bal,
        cell_currents_a=i_cell,
        internal_power_loss_w=p_int,
        total_balancing_power_w=tot_bal,
        total_internal_loss_w=tot_int,
        total_thermal_loss_w=tot_bal + tot_int,
        ocv_spread_v=ocv_spread,
        node_voltage_spread_v=node_spread,
        is_diagonally_dominant=is_strictly_diagonally_dominant(G),
        metadata={
            "max_abs_balancing_current_a": max((abs(c) for c in i_bal), default=0.0),
            "kcl_sum_cell_currents_a": sum(i_cell),  # Conservation check: must be ~0 A!
        },
    )


def solve_custom_linear_system(
    A: Sequence[Sequence[float]],
    b: Sequence[float],
    method: str = "doolittle",
    partial_pivoting: bool = False,
    compute_inverse: bool = True,
) -> LUResult:
    """Solve an arbitrary raw n x n linear system A x = b via Lab 14 LU (for viva & diagnostics)."""
    return lu_solve_system(
        A=A,
        b=b,
        method=method,
        compute_inverse=compute_inverse,
        partial_pivoting=partial_pivoting,
    )


__all__ = [
    "MIN_PACK_CELLS",
    "MAX_PACK_CELLS",
    "BatteryPackSpec",
    "BatteryPackSolution",
    "PACK_SCENARIOS",
    "SingularityError",
    "is_strictly_diagonally_dominant",
    "make_pack_spec",
    "assemble_balancing_network",
    "solve_battery_pack",
    "solve_custom_linear_system",
]
