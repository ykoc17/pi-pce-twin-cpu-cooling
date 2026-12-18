"""Shared Legendre basis and low-degree measured-setpoint diagnostics.

The cubic regressions reuse basis(). Only the linear and quadratic diagnostic
fits below certify derivative signs throughout the box from vertex checks.
"""

from dataclasses import dataclass
from itertools import product

import numpy as np
from numpy.polynomial.legendre import legder, legval
from scipy.optimize import LinearConstraint, minimize

from configs.data_config import INPUT_COLUMNS

SIGNS = np.array([1., 1., -1.])
VERTICES = np.array(list(product((-1., 1.), repeat=3)))
FEASIBILITY_TOLERANCE = 1e-6  # °C per standardized coordinate


def error_metrics(predicted, measured):
    error = np.asarray(predicted)-np.asarray(measured)
    spread = np.sum((measured-np.mean(measured))**2)
    return {"n": len(error), "RMSE_C": float(np.sqrt(np.mean(error**2))),
            "MAE_C": float(np.mean(abs(error))), "max_abs_error_C": float(np.max(abs(error))),
            "R2": float(1-np.sum(error**2)/spread) if spread > 0 else None}


def _values(values):
    values = np.asarray(values, dtype=float)
    if values.ndim != 2 or values.shape[1] != 3 or not np.isfinite(values).all():
        raise ValueError("Expected finite (N,3) inputs in CPU/inlet/fan order.")
    return values


def indices(degree):
    if degree not in (1, 2):
        raise ValueError("Only total degree 1 or 2 supports this vertex certificate.")
    return np.array(sorted((a for a in product(range(degree+1), repeat=3) if sum(a) <= degree),
                           key=lambda a: (sum(a), a)), dtype=int)


def basis(values, powers, derivative=None):
    values = _values(values)
    columns = []
    for alpha in powers:
        column = np.ones(len(values))
        for axis, order in enumerate(alpha):
            coeff = np.r_[np.zeros(order), 1.]
            if derivative == axis:
                coeff = legder(coeff)
            column *= np.sqrt(2*order+1)*legval(values[:, axis], coeff)
        columns.append(column)
    return np.column_stack(columns)


def derivative_constraints(powers):
    return np.vstack([SIGNS[axis]*basis(VERTICES, powers, derivative=axis) for axis in range(3)])


@dataclass
class PCEModel:
    degree: int
    method: str
    lower: np.ndarray
    upper: np.ndarray
    powers: np.ndarray
    coefficients: np.ndarray
    diagnostics: dict

    def standardized(self, values):
        return 2*(_values(values)-self.lower)/(self.upper-self.lower)-1

    def predict(self, values):
        return basis(self.standardized(values), self.powers)@self.coefficients

    def gradient(self, values):
        z = self.standardized(values)
        return np.column_stack([basis(z, self.powers, derivative=i)@self.coefficients
                                *2/(self.upper[i]-self.lower[i]) for i in range(3)])

    def reference_moments(self):
        """Moments of this polynomial under its independent uniform reference only."""
        return {"mean_C": float(self.coefficients[0]),
                "variance_C2": float(self.coefficients[1:]@self.coefficients[1:])}

    def to_dict(self):
        return {"degree": self.degree, "method": self.method, "lower": self.lower.tolist(),
                "upper": self.upper.tolist(), "powers": self.powers.tolist(),
                "coefficients": self.coefficients.tolist(), "diagnostics": self.diagnostics,
                "reference_moments": self.reference_moments(), "input_order": list(INPUT_COLUMNS)}


def fit_pce(inputs, targets, degree=2, *, monotonic=False):
    x = _values(inputs)
    y = np.asarray(targets, dtype=float)
    powers = indices(degree)
    if y.shape != (len(x),) or not np.isfinite(y).all() or len(y) < len(powers):
        raise ValueError("Need finite matching targets and at least as many rows as coefficients.")
    lower, upper = x.min(axis=0), x.max(axis=0)
    if np.any(upper <= lower):
        raise ValueError("Every training input must have a nonzero range.")
    A = basis(2*(x-lower)/(upper-lower)-1, powers)
    mean, scale = float(y.mean()), max(float(y.std()), 1.)
    normalized_y = (y-mean)/scale
    coefficients = np.linalg.lstsq(A, normalized_y, rcond=None)[0]
    B = derivative_constraints(powers)
    solver, iterations = "numpy.linalg.lstsq", 0
    if monotonic and (B@coefficients).min()*scale < -1e-10:
        row_norm = np.linalg.norm(B, axis=1)
        constraint = LinearConstraint(B/row_norm[:, None], 0., np.inf)
        def objective(c):
            error = A@c-normalized_y
            return float(error@error/len(y))
        def jacobian(c):
            return 2*A.T@(A@c-normalized_y)/len(y)
        solution = minimize(objective, np.zeros(len(powers)), jac=jacobian, method="SLSQP",
                            constraints=[constraint], options={"ftol": 1e-12,
                                                              "maxiter": 3000})
        if not solution.success:
            raise ValueError(f"Monotonicity-constrained fit did not converge: {solution.message}")
        coefficients = solution.x
        solver, iterations = "SciPy SLSQP; convex quadratic objective, linear inequalities", int(solution.nit)
    coefficients = coefficients*scale
    coefficients[0] += mean
    minimum = float((B@coefficients).min())
    if monotonic and minimum < -FEASIBILITY_TOLERANCE:
        raise ValueError(f"Monotonicity check failed: minimum signed derivative {minimum:g}")
    return PCEModel(degree, "monotonicity" if monotonic else "ordinary", lower, upper, powers,
                    coefficients, {"rows": len(y), "coefficients": len(powers),
                    "design_rank": int(np.linalg.matrix_rank(A)), "design_condition": float(np.linalg.cond(A)),
                    "solver": solver, "iterations": iterations,
                    "minimum_signed_derivative_normalized_C": minimum,
                    "monotonicity_tolerance_C": FEASIBILITY_TOLERANCE,
                    "synthetic_temperature_targets": 0, "regularization": "none"})
