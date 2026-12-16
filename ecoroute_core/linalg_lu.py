"""From-scratch LU Decomposition linear algebra engine (GSL-321 Lab 14).

Implements SRS FR-11.2, FR-11.3, FR-11.4, Section 2.4, NFR-05, and Issues #36, #37:
- Doolittle's Method (L_ii = 1) with zero/near-zero pivot checks (< 1e-12).
- Optional Partial-Pivoting Doolittle (PA = LU) for zero-pivot rescue.
- Crout's Method (U_ii = 1) with zero/near-zero pivot checks (< 1e-12).
- General forward substitution (Ly = b, dividing by L_ii) and backward substitution
  (Ux = y, dividing by U_ii) compatible with BOTH Doolittle and Crout factors.
- Determinant det(A) = prod(diag(L)) * prod(diag(U)) and matrix inverse A^-1 via LU columns.
- Infinity-norm verification residuals ||Ax - b||_inf, ||LU - A||_inf, ||A A^-1 - I||_inf.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from ecoroute_core.types import LUResult

DEFAULT_PIVOT_TOL = 1e-12


class SingularityError(ValueError):
    """Raised when a matrix is singular or encounters a zero/near-zero pivot."""

    def __init__(
        self,
        message: str,
        method: str = "lu",
        pivot_index: Optional[int] = None,
        pivot_value: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.method = method
        self.pivot_index = pivot_index
        self.pivot_value = pivot_value


def _validate_square_matrix(A: Sequence[Sequence[float]], name: str = "A") -> List[List[float]]:
    if not isinstance(A, Sequence) or isinstance(A, (str, bytes)) or len(A) == 0:
        raise ValueError(f"Matrix {name} must be a non-empty 2D sequence.")
    n = len(A)
    mat: List[List[float]] = []
    for i, row in enumerate(A):
        if not isinstance(row, Sequence) or isinstance(row, (str, bytes)) or len(row) != n:
            raise ValueError(
                f"Matrix {name} must be square ({n}x{n}); row {i} has length "
                f"{len(row) if isinstance(row, Sequence) else 'invalid'}."
            )
        clean_row: List[float] = []
        for j, val in enumerate(row):
            fval = float(val)
            if not math.isfinite(fval):
                raise ValueError(f"Non-finite entry in {name}[{i}][{j}]: {val}.")
            clean_row.append(fval)
        mat.append(clean_row)
    return mat


def _validate_vector(b: Sequence[float], expected_len: int, name: str = "b") -> List[float]:
    if not isinstance(b, Sequence) or isinstance(b, (str, bytes)):
        raise ValueError(f"Vector {name} must be a numeric sequence.")
    if len(b) != expected_len:
        raise ValueError(f"Vector {name} length ({len(b)}) must match matrix dimension ({expected_len}).")
    vec: List[float] = []
    for i, val in enumerate(b):
        fval = float(val)
        if not math.isfinite(fval):
            raise ValueError(f"Non-finite entry in {name}[{i}]: {val}.")
        vec.append(fval)
    return vec


# ======================================================================
# Pure-Python Matrix Algebra Helpers (Zero numpy.linalg.solve Usage)
# ======================================================================


def matmul(A: Sequence[Sequence[float]], B: Sequence[Sequence[float]]) -> List[List[float]]:
    """Compute matrix product C = A @ B from scratch."""
    m = len(A)
    k_dim = len(A[0]) if m else 0
    if len(B) != k_dim:
        raise ValueError(f"Incompatible shapes for matmul: ({m}x{k_dim}) and ({len(B)}x...).")
    n = len(B[0]) if k_dim else 0
    out = [[0.0] * n for _ in range(m)]
    for i in range(m):
        for k in range(k_dim):
            aik = float(A[i][k])
            if aik == 0.0:
                continue
            for j in range(n):
                out[i][j] += aik * float(B[k][j])
    return out


def matvec(A: Sequence[Sequence[float]], x: Sequence[float]) -> List[float]:
    """Compute matrix-vector product y = A @ x from scratch."""
    return [sum(float(aij) * float(xj) for aij, xj in zip(row, x)) for row in A]


def infinity_norm_vector(v: Sequence[float]) -> float:
    """Compute vector infinity norm ||v||_inf = max_i |v_i|."""
    return max((abs(float(val)) for val in v), default=0.0)


def infinity_norm_matrix(M: Sequence[Sequence[float]]) -> float:
    """Compute matrix infinity norm ||M||_inf = max_i sum_j |M_ij|."""
    return max((sum(abs(float(val)) for val in row) for row in M), default=0.0)


def lu_reconstruction_error(
    A: Sequence[Sequence[float]],
    L: Sequence[Sequence[float]],
    U: Sequence[Sequence[float]],
    permutation: Optional[Sequence[int]] = None,
) -> float:
    """Return ||L @ U - P @ A||_inf (where P = I when permutation is None)."""
    mat_a = _validate_square_matrix(A, "A")
    target = [mat_a[p] for p in permutation] if permutation is not None else mat_a
    prod = matmul(L, U)
    n = len(target)
    diff = [[prod[i][j] - target[i][j] for j in range(n)] for i in range(n)]
    return infinity_norm_matrix(diff)


def lu_residual_norm(
    A: Sequence[Sequence[float]],
    x: Sequence[float],
    b: Sequence[float],
) -> float:
    """Return linear system residual infinity norm ||A @ x - b||_inf."""
    ax = matvec(A, x)
    return infinity_norm_vector([axi - float(bi) for axi, bi in zip(ax, b)])


def inverse_residual_norm(
    A: Sequence[Sequence[float]],
    A_inv: Sequence[Sequence[float]],
) -> float:
    """Return matrix inverse verification residual ||A @ A^-1 - I||_inf."""
    prod = matmul(A, A_inv)
    n = len(prod)
    diff = [
        [prod[i][j] - (1.0 if i == j else 0.0) for j in range(n)]
        for i in range(n)
    ]
    return infinity_norm_matrix(diff)


# ======================================================================
# Doolittle's Method (L_ii = 1) & Crout's Method (U_ii = 1) (Issue #36)
# ======================================================================


def doolittle_lu(
    A: Sequence[Sequence[float]],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> Tuple[List[List[float]], List[List[float]]]:
    """Factorize square matrix A = L @ U using Doolittle's Method (unit lower diagonal L_ii = 1).

    Raises:
        SingularityError: If any pivot |U_ii| < ``pivot_tol`` (singular or requires pivoting).
    """
    mat = _validate_square_matrix(A, "A")
    n = len(mat)
    L = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    U = [[0.0] * n for _ in range(n)]

    for i in range(n):
        # Compute i-th row of U
        for j in range(i, n):
            s = sum(L[i][k] * U[k][j] for k in range(i))
            U[i][j] = mat[i][j] - s

        pivot = U[i][i]
        if abs(pivot) < pivot_tol:
            raise SingularityError(
                f"Doolittle LU encountered zero or near-zero pivot U[{i}][{i}] = {pivot:.3e} "
                f"(|pivot| < {pivot_tol:.1e}). Matrix is singular or requires row pivoting (PA = LU).",
                method="doolittle",
                pivot_index=i,
                pivot_value=pivot,
            )

        # Compute i-th column of L below diagonal
        for j in range(i + 1, n):
            s = sum(L[j][k] * U[k][i] for k in range(i))
            L[j][i] = (mat[j][i] - s) / pivot

    return L, U


def doolittle_lu_pivoted(
    A: Sequence[Sequence[float]],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> Tuple[Tuple[int, ...], List[List[float]], List[List[float]], int]:
    """Factorize P @ A = L @ U using Doolittle LU with partial row pivoting (SRS Section 2.4).

    Returns:
        ``(perm, L, U, num_swaps)`` where ``perm[i]`` gives the original row index placed at row ``i``.
    """
    mat = _validate_square_matrix(A, "A")
    n = len(mat)
    work = [row[:] for row in mat]
    perm = list(range(n))
    L = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    U = [[0.0] * n for _ in range(n)]
    swaps = 0

    for k in range(n):
        # Select pivot row maximizing |work[r][k]| for r in [k, n-1]
        pivot_row = max(range(k, n), key=lambda r: abs(work[r][k]))
        pivot_val = work[pivot_row][k]
        if abs(pivot_val) < pivot_tol:
            raise SingularityError(
                f"Pivoted Doolittle LU failed: matrix is singular at column {k} "
                f"(max available pivot |{pivot_val:.3e}| < {pivot_tol:.1e}).",
                method="doolittle_pivoted",
                pivot_index=k,
                pivot_value=pivot_val,
            )

        if pivot_row != k:
            work[k], work[pivot_row] = work[pivot_row], work[k]
            perm[k], perm[pivot_row] = perm[pivot_row], perm[k]
            for c in range(k):
                L[k][c], L[pivot_row][c] = L[pivot_row][c], L[k][c]
            swaps += 1

        for j in range(k, n):
            U[k][j] = work[k][j]

        for i in range(k + 1, n):
            factor = work[i][k] / U[k][k]
            L[i][k] = factor
            work[i][k] = 0.0
            for j in range(k + 1, n):
                work[i][j] -= factor * U[k][j]

    return tuple(perm), L, U, swaps


def crout_lu(
    A: Sequence[Sequence[float]],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> Tuple[List[List[float]], List[List[float]]]:
    """Factorize square matrix A = L @ U using Crout's Method (unit upper diagonal U_ii = 1).

    Raises:
        SingularityError: If any pivot |L_ii| < ``pivot_tol``.
    """
    mat = _validate_square_matrix(A, "A")
    n = len(mat)
    L = [[0.0] * n for _ in range(n)]
    U = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]

    for j in range(n):
        # Compute j-th column of L from diagonal downwards
        for i in range(j, n):
            s = sum(L[i][k] * U[k][j] for k in range(j))
            L[i][j] = mat[i][j] - s

        pivot = L[j][j]
        if abs(pivot) < pivot_tol:
            raise SingularityError(
                f"Crout LU encountered zero or near-zero pivot L[{j}][{j}] = {pivot:.3e} "
                f"(|pivot| < {pivot_tol:.1e}). Matrix is singular or requires row pivoting.",
                method="crout",
                pivot_index=j,
                pivot_value=pivot,
            )

        # Compute j-th row of U to the right of diagonal
        for i in range(j + 1, n):
            s = sum(L[j][k] * U[k][i] for k in range(j))
            U[j][i] = (mat[j][i] - s) / pivot

    return L, U


# ======================================================================
# Substitution, Determinant, Inverse & High-Level Solver (Issue #37)
# ======================================================================


def forward_substitution(
    L: Sequence[Sequence[float]],
    b: Sequence[float],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> List[float]:
    """Solve lower-triangular system L y = b, dividing by L_ii (works for Doolittle & Crout)."""
    mat_l = _validate_square_matrix(L, "L")
    n = len(mat_l)
    vec_b = _validate_vector(b, n, "b")
    y = [0.0] * n
    for i in range(n):
        diag = mat_l[i][i]
        if abs(diag) < pivot_tol:
            raise SingularityError(
                f"Forward substitution failed: zero diagonal L[{i}][{i}] = {diag:.3e}.",
                method="forward_substitution",
                pivot_index=i,
                pivot_value=diag,
            )
        s = sum(mat_l[i][j] * y[j] for j in range(i))
        y[i] = (vec_b[i] - s) / diag
    return y


def backward_substitution(
    U: Sequence[Sequence[float]],
    y: Sequence[float],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> List[float]:
    """Solve upper-triangular system U x = y, dividing by U_ii (works for Doolittle & Crout)."""
    mat_u = _validate_square_matrix(U, "U")
    n = len(mat_u)
    vec_y = _validate_vector(y, n, "y")
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        diag = mat_u[i][i]
        if abs(diag) < pivot_tol:
            raise SingularityError(
                f"Backward substitution failed: zero diagonal U[{i}][{i}] = {diag:.3e}.",
                method="backward_substitution",
                pivot_index=i,
                pivot_value=diag,
            )
        s = sum(mat_u[i][j] * x[j] for j in range(i + 1, n))
        x[i] = (vec_y[i] - s) / diag
    return x


def solve_lu(
    L: Sequence[Sequence[float]],
    U: Sequence[Sequence[float]],
    b: Sequence[float],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
    permutation: Optional[Sequence[int]] = None,
) -> List[float]:
    """Solve L U x = P b via general forward and backward substitution."""
    rhs = [float(b[p]) for p in permutation] if permutation is not None else [float(v) for v in b]
    y = forward_substitution(L, rhs, pivot_tol=pivot_tol)
    return backward_substitution(U, y, pivot_tol=pivot_tol)


def determinant_lu(
    L: Sequence[Sequence[float]],
    U: Sequence[Sequence[float]],
    swaps: int = 0,
) -> float:
    """Compute det(A) = (-1)^swaps * prod(diag(L)) * prod(diag(U))."""
    mat_l = _validate_square_matrix(L, "L")
    mat_u = _validate_square_matrix(U, "U")
    if len(mat_l) != len(mat_u):
        raise ValueError("L and U must have identical dimensions.")
    det = -1.0 if (swaps % 2 == 1) else 1.0
    for i in range(len(mat_l)):
        det *= mat_l[i][i] * mat_u[i][i]
    return det


def inverse_lu(
    L: Sequence[Sequence[float]],
    U: Sequence[Sequence[float]],
    pivot_tol: float = DEFAULT_PIVOT_TOL,
    permutation: Optional[Sequence[int]] = None,
) -> List[List[float]]:
    """Compute matrix inverse A^-1 by solving L U x_j = P e_j for each identity column j."""
    mat_l = _validate_square_matrix(L, "L")
    mat_u = _validate_square_matrix(U, "U")
    n = len(mat_l)
    if len(mat_u) != n:
        raise ValueError("L and U must have identical dimensions.")

    inv = [[0.0] * n for _ in range(n)]
    for col in range(n):
        e_col = [1.0 if r == col else 0.0 for r in range(n)]
        x_col = solve_lu(mat_l, mat_u, e_col, pivot_tol=pivot_tol, permutation=permutation)
        for row in range(n):
            inv[row][col] = x_col[row]
    return inv


def lu_solve_system(
    A: Sequence[Sequence[float]],
    b: Optional[Sequence[float]] = None,
    method: str = "doolittle",
    compute_inverse: bool = True,
    partial_pivoting: bool = False,
    pivot_tol: float = DEFAULT_PIVOT_TOL,
) -> LUResult:
    """Complete Lab 14 LU pipeline: decompose A, solve Ax=b, compute det(A), A^-1 & residuals."""
    mat_a = _validate_square_matrix(A, "A")
    n = len(mat_a)
    vec_b = _validate_vector(b, n, "b") if b is not None else None

    mode = method.strip().lower()
    perm: Optional[Tuple[int, ...]] = None
    swaps = 0

    if mode == "doolittle":
        if partial_pivoting:
            perm, L, U, swaps = doolittle_lu_pivoted(mat_a, pivot_tol=pivot_tol)
            method_tag = "doolittle_pivoted"
        else:
            L, U = doolittle_lu(mat_a, pivot_tol=pivot_tol)
            method_tag = "doolittle"
    elif mode == "crout":
        if partial_pivoting:
            # Crout uses L_ii pivots; note clearly if partial_pivoting requested
            perm, L_d, U_d, swaps = doolittle_lu_pivoted(mat_a, pivot_tol=pivot_tol)
            # Re-scale D from U_d diagonal into L so U becomes unit upper-triangular (Crout form!)
            L = [[L_d[i][j] * U_d[j][j] for j in range(n)] for i in range(n)]
            U = [
                [
                    (1.0 if i == j else (U_d[i][j] / U_d[i][i] if j > i else 0.0))
                    for j in range(n)
                ]
                for i in range(n)
            ]
            method_tag = "crout_pivoted"
        else:
            L, U = crout_lu(mat_a, pivot_tol=pivot_tol)
            method_tag = "crout"
    else:
        raise ValueError(f"Unsupported LU method '{method}'. Choose 'doolittle' or 'crout'.")

    x_sol: Optional[List[float]] = None
    residual: Optional[float] = None
    if vec_b is not None:
        x_sol = solve_lu(L, U, vec_b, pivot_tol=pivot_tol, permutation=perm)
        residual = lu_residual_norm(mat_a, x_sol, vec_b)

    det = determinant_lu(L, U, swaps=swaps)
    inv_mat: Optional[List[List[float]]] = None
    inv_err: Optional[float] = None
    if compute_inverse:
        inv_mat = inverse_lu(L, U, pivot_tol=pivot_tol, permutation=perm)
        inv_err = inverse_residual_norm(mat_a, inv_mat)

    recon_err = lu_reconstruction_error(mat_a, L, U, permutation=perm)

    return LUResult(
        method=method_tag,
        L=L,
        U=U,
        x=x_sol,
        determinant=det,
        inverse=inv_mat,
        residual_norm=residual,
        permutation=perm,
        metadata={
            "dimension": n,
            "swaps": swaps,
            "partial_pivoting": partial_pivoting,
            "reconstruction_error": recon_err,
            "inverse_residual_norm": inv_err,
        },
    )
