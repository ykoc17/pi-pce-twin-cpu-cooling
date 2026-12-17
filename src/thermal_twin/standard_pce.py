"""Orthonormal Legendre regression for prescribed-power M1. No fitting of input bounds."""
from dataclasses import dataclass
from itertools import product
import json
from math import comb
from pathlib import Path

import numpy as np

from thermal_twin.monotonic_pce import basis as standardized_basis

INPUTS = ("P_W","T_inlet_C","S_fraction")
TARGET = "T_max_C"
FORMAT = "standard-legendre-v1"


def terms(degree):
    if type(degree) is not int or degree < 0:
        raise ValueError("Nonnegative integer degree required")
    return comb(3+degree,degree)


def indices(degree):
    count = terms(degree)
    powers = sorted((p for p in product(range(degree+1),repeat=3) if sum(p)<=degree),
                    key=lambda p:(sum(p),p))
    if len(powers)!=count:
        raise ArithmeticError("Incomplete total-degree basis")
    return np.asarray(powers)


def admissible(n,degree,min_ratio=2.):
    if not np.isfinite(min_ratio) or min_ratio<1:
        raise ValueError("Minimum ratio must be finite and at least one")
    return n/terms(degree)>=min_ratio


def domain(bounds):
    b = np.asarray(bounds,float)
    if b.shape!=(3,2) or not np.isfinite(b).all() or np.any(b[:,1]<=b[:,0]):
        raise ValueError("Expected three finite increasing intervals")
    return b


def standardize(inputs,bounds):
    b = domain(bounds)
    x = np.atleast_2d(np.asarray(inputs,float))
    if x.ndim!=2 or x.shape[1]!=3 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected finite rows in P_W, T_inlet_C, S_fraction order")
    if np.any((x<b[:,0])|(x>b[:,1])):
        raise ValueError("Outside the reference domain")
    return 2*(x-b[:,0])/np.ptp(b,axis=1)-1


def basis(inputs,bounds,degree,derivative=None):
    """Return N × terms. Optional derivative axis is in physical units."""
    z = standardize(inputs,bounds)
    if derivative is not None and derivative not in range(3):
        raise ValueError("Derivative axis must be 0, 1 or 2")
    a = standardized_basis(z,indices(degree),derivative)
    if derivative is not None:
        a *= 2/np.ptp(domain(bounds)[derivative])
    return a


@dataclass
class StandardPCE:
    bounds: np.ndarray
    degree: int
    coefficients: np.ndarray

    def __post_init__(self):
        self.bounds = domain(self.bounds).copy()
        self.coefficients = np.asarray(self.coefficients,float).copy()
        if self.coefficients.shape!=(terms(self.degree),) or not np.isfinite(self.coefficients).all():
            raise ValueError("Invalid coefficients")

    def predict(self,x):
        return basis(x,self.bounds,self.degree)@self.coefficients

    def gradient(self,x):
        return np.column_stack([basis(x,self.bounds,self.degree,i)@self.coefficients for i in range(3)])

    def mean(self):
        return float(self.coefficients[0])

    def variance(self):
        return float(self.coefficients[1:]@self.coefficients[1:])

    def save(self,path,metadata):
        payload = dict(format=FORMAT,status="provisional",inputs=INPUTS,target=TARGET,
                       reference="independent uniform",degree=self.degree,bounds=self.bounds.tolist(),
                       powers=indices(self.degree).tolist(),coefficients=self.coefficients.tolist(),
                       mean_C=self.mean(),variance_K2=self.variance(),metadata=metadata)
        Path(path).write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")

    @classmethod
    def load(cls,path):
        obj = json.loads(Path(path).read_text())
        if (obj["format"]!=FORMAT or tuple(obj["inputs"])!=INPUTS or obj["target"]!=TARGET
            or obj["reference"]!="independent uniform" or obj["powers"]!=indices(obj["degree"]).tolist()):
            raise ValueError("Incompatible coordinate system or polynomial basis")
        return cls(obj["bounds"],obj["degree"],obj["coefficients"])


def solve(matrix,y,degree,min_ratio=2.):
    """SVD least squares on an already evaluated design. Reject rank deficiency."""
    a,y = np.asarray(matrix,float),np.asarray(y,float)
    if (a.ndim!=2 or a.shape[1]!=terms(degree) or y.shape!=(len(a),)
        or not np.isfinite(a).all() or not np.isfinite(y).all()):
        raise ValueError("Incompatible or nonfinite regression data")
    if not admissible(len(a),degree,min_ratio):
        raise ValueError("Insufficient fitting rows for the requested degree")
    coef,_,rank,sigma = np.linalg.lstsq(a,y,rcond=None)
    if rank!=a.shape[1]:
        raise ValueError("Rank-deficient design")
    return coef,dict(rank=int(rank),singular_values=sigma.tolist(),condition=float(sigma[0]/sigma[-1]),
                     n_fit=len(a),n_basis=len(coef),ratio=len(a)/len(coef))


def fit(inputs,y,bounds,degree,min_ratio=2.):
    z = standardize(inputs,bounds)
    if not admissible(len(z),degree,min_ratio):
        raise ValueError("Insufficient fitting rows for the requested degree")
    coef,info = solve(standardized_basis(z,indices(degree)),y,degree,min_ratio)
    return StandardPCE(bounds,degree,coef),info
