"""Pytest verification suite for Lab 14 (Doolittle & Crout LU + Multi-Cell Battery Pack).

Verifies SRS FR-11.1 - FR-11.4, NFR-05, and Issues #35, #36, #37, #46:
- Doolittle (L_ii = 1) and Crout (U_ii = 1) produce exact L @ U == A within 1e-10.
- General forward/backward substitution solves Ax = b with ||Ax - b||_inf < 1e-10.
- Determinant det(A) and inverse A^-1 match SymPy exact Matrix.det() and Matrix.inv()
  with ||A * A^-1 - I||_inf < 1e-10.
- 2-cell through 8-cell EV battery pack conductance matrices are symmetric, tridiagonal,
  strictly diagonally dominant, conserve Kirchhoff current (sum I_cell == 0), and agree
  between Doolittle and Crout.
- Optional partial pivoting (PA = LU) rescues zero-pivot non-singular matrices cleanly.
"""

from __future__ import annotations

import pytest
import sympy as sp

from ecoroute_core.linalg_lu import (
    SingularityError,
    crout_lu,
    determinant_lu,
    doolittle_lu,
    inverse_lu,
    inverse_residual_norm,
    lu_reconstruction_error,
    lu_residual_norm,
    lu_solve_system,
    solve_lu,
)
from physics.battery_pack import (
    PACK_SCENARIOS,
    assemble_balancing_network,
    is_strictly_diagonally_dominant,
    make_pack_spec,
    solve_battery_pack,
)


@pytest.mark.sympy
@pytest.mark.parametrize("method", ["doolittle", "crout"])
def test_lab14_doolittle_and_crout_vs_sympy_matrix(method: str):
    """Verify LU decomposition, solution x, determinant, and inverse against SymPy Matrix."""
    A = [
        [2.0, -1.0, -2.0],
        [-4.0, 6.0, 3.0],
        [-4.0, -2.0, 8.0],
    ]
    b = [-1.0, 13.0, -6.0]

    sym_A = sp.Matrix(A)
    sym_b = sp.Matrix(b)
    exact_x = [float(v) for v in sym_A.LUsolve(sym_b)]
    exact_det = float(sym_A.det())
    exact_inv = [[float(v) for v in sym_A.inv().row(i)] for i in range(3)]

    res = lu_solve_system(A, b, method=method, compute_inverse=True)

    # Check canonical unit diagonal convention
    if method == "doolittle":
        assert all(res.L[i][i] == pytest.approx(1.0, abs=1e-12) for i in range(3))
    else:
        assert all(res.U[i][i] == pytest.approx(1.0, abs=1e-12) for i in range(3))

    # Strict NFR-05 accuracy thresholds (< 1e-10)
    assert res.metadata["reconstruction_error"] < 1e-10
    assert res.residual_norm is not None and res.residual_norm < 1e-10
    assert res.metadata["inverse_residual_norm"] < 1e-10

    assert res.determinant == pytest.approx(exact_det, abs=1e-9)
    assert res.x is not None
    for xi, ex in zip(res.x, exact_x):
        assert xi == pytest.approx(ex, abs=1e-10)
    assert res.inverse is not None
    for i in range(3):
        for j in range(3):
            assert res.inverse[i][j] == pytest.approx(exact_inv[i][j], abs=1e-10)


def test_lab14_low_level_functions_match_high_level():
    """Verify individual doolittle_lu, crout_lu, solve_lu, determinant_lu, inverse_lu APIs."""
    A = [
        [4.0, 1.0, 2.0, 0.5],
        [1.0, 5.0, 0.5, 1.0],
        [2.0, 0.5, 6.0, 1.5],
        [0.5, 1.0, 1.5, 4.5],
    ]
    b = [10.0, 12.0, 15.0, 9.0]

    Ld, Ud = doolittle_lu(A)
    Lc, Uc = crout_lu(A)
    assert lu_reconstruction_error(A, Ld, Ud) < 1e-12
    assert lu_reconstruction_error(A, Lc, Uc) < 1e-12

    xd = solve_lu(Ld, Ud, b)
    xc = solve_lu(Lc, Uc, b)
    assert lu_residual_norm(A, xd, b) < 1e-12
    assert lu_residual_norm(A, xc, b) < 1e-12
    assert all(abs(a - c) < 1e-11 for a, c in zip(xd, xc))

    assert determinant_lu(Ld, Ud) == pytest.approx(determinant_lu(Lc, Uc), rel=1e-12)

    inv_d = inverse_lu(Ld, Ud)
    inv_c = inverse_lu(Lc, Uc)
    assert inverse_residual_norm(A, inv_d) < 1e-12
    assert inverse_residual_norm(A, inv_c) < 1e-12


@pytest.mark.parametrize("num_cells", [2, 3, 4, 5, 6, 7, 8])
def test_lab14_ev_battery_pack_2_to_8_cells_doolittle_and_crout(num_cells: int):
    """Verify n-cell EV battery pack matrix is symmetric tridiagonal, SDD, KCL-exact, and residual < 1e-10."""
    voltages = [4.18 - 0.03 * i + (0.04 if i % 2 == 1 else 0.0) for i in range(num_cells)]
    r_int = [0.030 + 0.005 * i for i in range(num_cells)]
    r_bal = [2.0 + 0.1 * i for i in range(num_cells - 1)]

    G, I_src, spec = assemble_balancing_network(voltages, r_int, r_bal)
    assert is_strictly_diagonally_dominant(G) is True

    # Symmetric & tridiagonal structure verification
    for i in range(num_cells):
        for j in range(num_cells):
            assert G[i][j] == pytest.approx(G[j][i], abs=1e-14)
            if abs(i - j) > 1:
                assert G[i][j] == 0.0

    sol_d = solve_battery_pack(spec, method="doolittle")
    sol_c = solve_battery_pack(spec, method="crout")

    assert sol_d.lu_result.residual_norm < 1e-10
    assert sol_c.lu_result.residual_norm < 1e-10
    assert sol_d.lu_result.metadata["inverse_residual_norm"] < 1e-10
    assert sol_d.lu_result.determinant > 0.0
    assert sol_d.lu_result.determinant == pytest.approx(sol_c.lu_result.determinant, rel=1e-11)

    # Doolittle and Crout node voltages agree to machine precision
    for vd, vc in zip(sol_d.node_voltages_v, sol_c.node_voltages_v):
        assert vd == pytest.approx(vc, abs=1e-11)

    # Kirchhoff Current Law conservation: sum of all net currents leaving cells == 0
    assert abs(sol_d.metadata["kcl_sum_cell_currents_a"]) < 1e-11
    # Balancing reduces terminal voltage spread compared to open-circuit voltage spread
    assert sol_d.node_voltage_spread_v <= sol_d.ocv_spread_v + 1e-12
    assert sol_d.total_thermal_loss_w >= 0.0


def test_lab14_preset_pack_scenarios_and_pivoting_rescue():
    """Verify all bundled EV pack scenarios solve cleanly and PA=LU rescues zero-pivot matrix."""
    for key, cfg in PACK_SCENARIOS.items():
        spec = make_pack_spec(
            cfg["cell_voltages_v"],
            cfg["internal_resistances_ohm"],
            cfg["balancing_resistances_ohm"],
            label=cfg["label"],
        )
        sol = solve_battery_pack(spec, method="doolittle")
        assert sol.lu_result.residual_norm < 1e-10, f"Scenario {key} exceeded residual tolerance"

    # Zero leading pivot but non-singular matrix
    A_zero_pivot = [
        [0.0, 2.0, 1.0],
        [1.0, -2.0, -3.0],
        [-1.0, 1.0, 2.0],
    ]
    b = [5.0, -6.0, 3.0]

    with pytest.raises(SingularityError):
        lu_solve_system(A_zero_pivot, b, method="doolittle", partial_pivoting=False)

    rescued_d = lu_solve_system(A_zero_pivot, b, method="doolittle", partial_pivoting=True)
    rescued_c = lu_solve_system(A_zero_pivot, b, method="crout", partial_pivoting=True)
    assert rescued_d.residual_norm < 1e-12
    assert rescued_c.residual_norm < 1e-12
    assert rescued_d.metadata["inverse_residual_norm"] < 1e-12
    assert rescued_d.determinant == pytest.approx(float(sp.Matrix(A_zero_pivot).det()), abs=1e-10)
