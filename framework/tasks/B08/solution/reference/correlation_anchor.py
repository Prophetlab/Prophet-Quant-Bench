"""Sample correlation anchor with fixed 50% shrinkage."""
import numpy as np


def estimate_constant_corr_lw(s) -> np.ndarray:
    R = np.nan_to_num(np.asarray(s["returns"], dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    Rc = R - R.mean(axis=0, keepdims=True)
    S = (Rc.T @ Rc) / max(len(Rc) - 1, 1)
    var = np.maximum(np.diag(S), 1e-8)
    sd = np.sqrt(var)
    C = np.clip(S / np.outer(sd, sd), -0.999, 0.999)
    np.fill_diagonal(C, 1.0)
    n = len(sd)
    rbar = float(C.sum() - n) / max(n * (n - 1), 1)
    C_tgt = np.full((n, n), rbar, dtype=np.float64)
    np.fill_diagonal(C_tgt, 1.0)
    C_shrunk = 0.50 * C + 0.50 * C_tgt
    ev, V = np.linalg.eigh(C_shrunk)
    C_shrunk = (V * np.maximum(ev, 1e-4)) @ V.T
    d = np.sqrt(np.maximum(np.diag(C_shrunk), 1e-12))
    C_shrunk = C_shrunk / np.outer(d, d)
    Sig = C_shrunk * np.outer(sd, sd)
    return 0.5 * (Sig + Sig.T)

