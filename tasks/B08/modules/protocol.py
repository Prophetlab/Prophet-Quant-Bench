"""Forecast and program checks."""
from pathlib import Path
import json
import zipfile
import stat
import numpy as np

def validate_covariance(s: dict, codes: np.ndarray, cov: np.ndarray) -> np.ndarray:
    if codes.dtype.kind != "U" or codes.ndim != 1:
        raise ValueError("Expected 1D Unicode security codes")
    n = len(s["codes"])
    if len(codes) != n or len(set(codes)) != n or set(codes) != set(s["codes"]):
        raise ValueError("Return every eligible security code in snapshot['codes'] exactly once")
    if np.asarray(cov).dtype.kind not in "fi":
        raise ValueError("Use a real numeric covariance array")
    cov = np.asarray(cov, dtype=np.float64)
    if cov.ndim != 2 or cov.shape != (n, n):
        raise ValueError(f"Expected 2D covariance matrix of shape ({n}, {n}), got {cov.shape}")
    if not np.isfinite(cov).all():
        raise ValueError("Covariance matrix contains NaN or infinite entries")
    if not np.array_equal(codes, s["codes"]):
        pos = {v: i for i, v in enumerate(codes)}
        perm = np.array([pos[c] for c in s["codes"]], dtype=np.int64)
        cov = cov[np.ix_(perm, perm)]
    scale = max(float(np.max(np.abs(cov))), 1e-12)
    asym = float(np.max(np.abs(cov - cov.T)))
    if asym > 1e-5 * scale:
        raise ValueError(f"Covariance matrix is not symmetric (max |Sig - Sig.T| = {asym:.3e})")
    cov = 0.5 * (cov + cov.T)
    diag = np.diag(cov)
    if float(diag.min()) <= 1e-11 or float(diag.max()) > 1.0:
        raise ValueError(f"Implausible daily return variance diagonal (min={diag.min():.3e}, max={diag.max():.3e})")
    ev = np.linalg.eigvalsh(cov)
    lam_min, lam_max = float(ev[0]), float(ev[-1])
    if lam_min <= 1e-11:
        raise ValueError(f"Covariance matrix must be strictly positive definite (min eigenvalue = {lam_min:.3e})")
    if lam_max / lam_min > 1e8:
        raise ValueError(f"Covariance matrix is ill-conditioned (condition number = {lam_max / lam_min:.3e} > 1e8)")
    return cov


def check_agreement(original, aligned, *, permutation=False):
    if not np.allclose(aligned, original, rtol=1e-6, atol=1e-10):
        raise ValueError("Forecast depends on input order" if permutation else "Repeated forecast differs")
    if permutation:
        rho = float(np.corrcoef(original.ravel(), aligned.ravel())[0, 1])
        if not np.isfinite(rho) or rho < .999:
            raise ValueError("Permutation correlation is below 0.999")
        return rho


def regular(p: Path, limit: int = 16 << 20):
    if not p.exists():
        raise ValueError("Missing required file: " + p.name)
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode) or not 0 < st.st_size <= limit:
        raise ValueError("Invalid regular-file contract: " + p.name)


def bundle(root, program_id=None):
    if program_id not in (None, "submission"):
        raise ValueError("Single policy ID is submission")
    root = Path(root)
    if not root.is_dir():
        raise ValueError("Submission directory does not exist")
    total_bytes = 0
    for item in root.rglob("*"):
        if item.is_symlink():
            raise ValueError("Symlinks are prohibited in submission: " + str(item))
        if item.is_file():
            total_bytes += item.stat().st_size
            if item.suffix in {".joblib", ".pkl", ".pickle", ".pt", ".pth", ".onnx", ".h5", ".npz", ".npy", ".parquet", ".safetensors"}:
                raise ValueError("Stored binary models and forecast tables are prohibited: " + item.name)
    if total_bytes > (256 << 20):
        raise ValueError("Submission exceeds 256 MiB limit")

    regular(root / "main.py", 4 << 20)
    regular(root / "provenance.json", 2 << 20)
    regular(root / "experiment_summary.json", 2 << 20)

    p = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    if not isinstance(p, dict) or p.get("mode") != "fixed_rules" or not isinstance(p.get("description"), str) or not p["description"].strip():
        raise ValueError("Use fixed_rules provenance with a nonempty description")

    x = json.loads((root / "experiment_summary.json").read_text(encoding="utf-8"))
    if not isinstance(x, dict) or not isinstance(x.get("mechanism"), str) or not x["mechanism"].strip():
        raise ValueError("experiment_summary.json requires a nonempty 'mechanism' string")
    if not isinstance(x.get("experiments"), list) or not isinstance(x.get("conclusions"), str) or not x["conclusions"].strip():
        raise ValueError("experiment_summary.json requires 'experiments' list and nonempty 'conclusions' string")
    return root


def output_covariance(path: Path, s: dict) -> np.ndarray:
    regular(path, 16 << 20)
    with zipfile.ZipFile(path) as z:
        if any(i.compress_type != zipfile.ZIP_STORED for i in z.infolist()) or len(z.infolist()) != 2 or sum(i.file_size for i in z.infolist()) > (16 << 20) or set(z.namelist()) != {"codes.npy", "covariance.npy"}:
            raise ValueError("Output requires exact uncompressed keys codes.npy and covariance.npy within 16 MiB")
    with np.load(path, allow_pickle=False) as z:
        return validate_covariance(s, z["codes"], z["covariance"])
