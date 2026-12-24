"""Publish the approved training-only release from the repository root."""
import hashlib
import json
from pathlib import Path
import tempfile
import shutil

import numpy as np

from thermal_twin import standard_pce as pce

VERSION = "M1-A-cubic-v1"
BUNDLE = Path("models") / VERSION
ROLES = {"primary": "pi_pce", "comparison": "standard_pce"}
CRITERIA = "97b431111db5d287c757a59ce7563db87e2b1b3aea7e5b03ace2498da51b36a8"
MANIFEST = "4d0693f6fa2f19d38190f6b694ef876edb84bf8b85d4540d90d4dceb189a9038"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def verify(root=BUNDLE, *, expected=None):
    path = root / "manifest.json"
    if sha(path) != (MANIFEST if expected is None else expected):
        raise ValueError("Unexpected release manifest")
    manifest = json.loads(path.read_text())
    for name, expected in manifest["sha256"].items():
        if sha(root / name) != expected:
            raise ValueError(f"Changed frozen artifact {name}")
    return manifest


def load_frozen(role="primary", root=BUNDLE):
    manifest = verify(root)
    return pce.StandardPCE.load(root / (manifest["roles"][role] + ".json"))


def publish(dest=BUNDLE, *, reproduce_against=None):
    from thermal_twin import pi_pce, pce_study as study

    if dest.exists():
        raise FileExistsError(dest)
    data, bounds = study.load_stage("A")
    x, y = data[list(pce.INPUTS)], data[pce.TARGET].to_numpy()
    cfg = Path("configs/experiments")
    review = Path("results/sequential_review/A")
    sources = {
        "train.csv": study.ROOT/"A/train.csv",
        "splits.json": Path("results/pce_splits/A.json"),
        "criteria.json": cfg/"sequential_review.json",
        "cfd.json": Path("configs/cfd/validation_v1.json"),
        "regression.json": cfg/"standard_pce.json",
        "constraints.json": cfg/"pi_pce.json",
        "prior_review.json": review/"recommendation.json",
        "candidates.csv": review/"candidates.csv",
    }
    decision = json.loads(sources["prior_review.json"].read_text())
    if (len(data) != 50 or decision["recommendation"] != "STOP"
            or decision["passing_degrees"] != dict.fromkeys(ROLES.values(), 3)
            or sha(sources["criteria.json"]) != CRITERIA
            or decision["criteria_sha256"] != CRITERIA
            or decision["training_sha256"] != sha(sources["train.csv"])
            or decision["splits_sha256"] != sha(sources["splits.json"])):
        raise ValueError("Stage A approval mismatch")

    regression = json.loads(sources["regression.json"].read_text())
    constraints = json.loads(sources["constraints.json"].read_text())
    settings = {k:v for k,v in constraints.items() if k != "selection"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp)/VERSION
        root.mkdir()
        for name, source in sources.items():
            shutil.copyfile(source, root/name)
        for role, family in ROLES.items():
            source = Path("results")/family/"A/provisional.json"
            obj = json.loads(source.read_text())
            meta = obj["metadata"]
            if (meta["train_sha256"] != decision["training_sha256"]
                    or meta["split_sha256"] != decision["splits_sha256"]
                    or meta["model_sha256"] != [sha(root/"cfd.json")]
                    or meta.get("configuration", meta.get("regression")) != regression
                    or (family == "pi_pce" and meta["constraints"] != constraints)):
                raise ValueError(f"Stale {family} provenance")
            if family == "pi_pce":
                model, info = pi_pce.fit(x, y, bounds, 3, regression["min_ratio"], **settings)
                if info["method"] != "feasible OLS":
                    raise ValueError("Expected feasible unconstrained cubic")
            else:
                model, _ = pce.fit(x, y, bounds, 3, regression["min_ratio"])
            original = pce.StandardPCE.load(source)
            np.testing.assert_array_equal(original.bounds, bounds)
            np.testing.assert_array_equal(original.coefficients, model.coefficients)
            meta["split_file"] = "splits.json"
            obj.update(status="frozen", version=VERSION, family=family, role=role)
            write(root/(family+".json"), obj)
        models = [pce.StandardPCE.load(root/(f+".json")) for f in ROLES.values()]
        np.testing.assert_array_equal(models[0].coefficients, models[1].coefficients)
        write(root/"manifest.json", dict(
            version=VERSION, decision="STOP approved", roles=ROLES,
            selection="Methodological consistency on a training-only tie",
            independent_validation="Separate approval required before testing and moment checks",
            sample_ids=data.sample_id.tolist(), inputs=list(pce.INPUTS), target=pce.TARGET,
            bounds=bounds.tolist(), reference="independent uniform",
            transform="xi_i = 2*(x_i-lower_i)/(upper_i-lower_i)-1, reject outside bounds",
            basis="product_i sqrt(2*k_i+1)*Legendre_k_i(xi_i), sum(k_i)<=3, ordered by powers",
            sha256={p.name:sha(p) for p in sorted(root.iterdir())}))
        print(sha(root/"manifest.json"))
        if reproduce_against is None:
            verify(root)
        else:
            # Fresh timings and run IDs cannot share the archive digest.
            # Require the original signed reference and compare both new fits.
            reference = verify(reproduce_against)
            local = verify(root, expected=sha(root/"manifest.json"))
            for key in ("sample_ids", "bounds", "roles", "basis", "inputs", "target"):
                if local[key] != reference[key]:
                    raise ValueError(f"Different reproduction specification: {key}")
            for family in ROLES.values():
                before = pce.StandardPCE.load(reproduce_against/(family+".json"))
                after = pce.StandardPCE.load(root/(family+".json"))
                np.testing.assert_allclose(before.coefficients, after.coefficients,
                                           rtol=0, atol=1e-5)
        root.rename(dest)


if __name__ == "__main__":
    publish()
