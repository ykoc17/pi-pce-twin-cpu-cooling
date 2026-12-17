"""Constrained Legendre regression for prescribed-power M1."""
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize, LinearConstraint

from thermal_twin import standard_pce as pce

SIGNS = np.array([1.,1.,-1.])


def grid(bounds,side):
    if type(side) is not int or side<2:
        raise ValueError("At least two nodes per axis")
    return np.stack(np.meshgrid(*[np.linspace(lo,hi,side) for lo,hi in pce.domain(bounds)],
                                indexing="ij"),axis=-1).reshape(-1,3)


def constraints(points,bounds,degree):
    """Signed physical derivative rows, grouped by P, inlet and S."""
    return np.vstack([sign*pce.basis(points,bounds,degree,j) for j,sign in enumerate(SIGNS)])


class ConstrainedSolver:
    """Precompute fixed input-only matrices once for all folds at each degree."""
    def __init__(self,bounds,collocation_side=5,diagnostic_side=31,tol=1e-8,max_refinements=30):
        if not (3<=collocation_side<diagnostic_side and 0<tol<1 and max_refinements>=0):
            raise ValueError("Invalid collocation settings")
        self.bounds = pce.domain(bounds).copy()
        self.side = collocation_side
        self.diagnostic_side = diagnostic_side
        self.tol = tol
        self.limit = max_refinements
        self.cache = {}

    def matrices(self,p):
        if p<1:
            raise ValueError("Positive degree required")
        if p not in self.cache:
            seeds = grid(self.bounds,2 if p<=2 else self.side)
            initial = constraints(seeds,self.bounds,p)
            dense = constraints(grid(self.bounds,self.diagnostic_side),self.bounds,p)
            self.cache[p] = initial,dense
        return self.cache[p]

    def diagnostics(self,matrix,c,prefix):
        v = (matrix@c).reshape(3,-1)
        result = {}
        for label,margin in zip(("P","T","S"),v):
            result[prefix+"_"+label+"_min"] = float(margin.min())
            result[prefix+"_"+label+"_violations"] = int((margin < -self.tol).sum())
        return result

    def __call__(self,a,y,degree,min_ratio=2.):
        ols,info = pce.solve(a,y,degree,min_ratio)
        initial,dense = self.matrices(degree)
        rows = initial
        c = ols
        iterations = refinements = qp_calls = 0
        stationarity = 0.
        added = []
        # With A = QR, z = R(c - c_OLS), minimize 0.5*||z||².
        # The feasible OLS solution is already the constrained minimum.
        r = None
        for step in range(self.limit+1):
            if (rows@c).min() < -self.tol:
                if r is None:
                    r = np.linalg.qr(a,mode="r")
                b = solve_triangular(r.T,rows.T,lower=True).T
                scale = np.linalg.norm(b,axis=1)
                b = b/scale[:,None]
                lb = -(rows@ols)/scale
                result = minimize(lambda z:.5*(z@z),np.zeros(len(ols)),jac=lambda z:z,
                                  method="SLSQP",constraints=LinearConstraint(b,lb,np.inf),
                                  options={"ftol":1e-12,"maxiter":500})
                iterations += int(result.nit)
                qp_calls += 1
                c = ols+solve_triangular(r,result.x)
                stationarity = float(np.linalg.norm(result.x-b.T@result.multipliers,np.inf))
                if (not result.success or not np.isfinite(c).all() or (rows@c).min() < -self.tol
                    or stationarity>1e-6):
                    raise RuntimeError(f"Constrained solve failed: {result.message}, KKT {stationarity}")
            margins = (dense@c).reshape(3,-1)
            if margins.min()>=-self.tol:
                break
            if degree<=2 or step>=self.limit:
                raise RuntimeError("Derivative screening failed. No model accepted.")
            worst = [int(j*len(v)+v.argmin()) for j,v in enumerate(margins) if v.min() < -self.tol]
            rows = np.vstack((rows,dense[worst]))
            added.extend(worst)
            refinements += 1
        info.update(self.diagnostics(dense,ols,"ols"))
        info.update(self.diagnostics(dense,c,"pi"))
        info.update(method="SLSQP" if qp_calls else "feasible OLS",converged=True,
                    sign_scope="global affine derivative" if degree<=2 else "sampled",
                    qp_calls=qp_calls,iterations=iterations,refinements=refinements,
                    initial_rows=len(initial),added_rows=added,diagnostic_points=len(dense)//3,
                    min_constraint_margin=float((rows@c).min()),stationarity=stationarity,
                    coefficient_change_K=float(np.linalg.norm(c-ols)),
                    training_sse_increase=float(np.linalg.norm(a@(c-ols))**2))
        return c,info


def fit(inputs,y,bounds,degree,min_ratio=2.,**settings):
    x = pce.standardize(inputs,bounds)
    if not pce.admissible(len(x),degree,min_ratio):
        raise ValueError("Insufficient fitting rows")
    a = pce.basis(inputs,bounds,degree)
    c,info = ConstrainedSolver(bounds,**settings)(a,np.asarray(y,float),degree,min_ratio)
    return pce.StandardPCE(bounds,degree,c),info
