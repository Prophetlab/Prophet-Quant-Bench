"""Public shrinkage and diagonal comparison methods."""
import numpy as np

def textbook_lw_cov(s: dict) -> np.ndarray:
    """Declared zero-improvement Baseline: 250-session sample variance with 50% constant-correlation linear shrinkage."""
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


def baseline(s: dict) -> np.ndarray:
    return textbook_lw_cov(s)


def diagonal_har_shadow(s: dict) -> np.ndarray:
    """Shadow Diagnostic 1 (Zero-Network Diagonal Multi-Horizon Variance Control):
    Uses 20/60/250-session pairwise-observed return variances with ZERO off-diagonal cross-asset correlations.
    """
    R = np.asarray(s["returns"], dtype=np.float64)
    M = np.isfinite(R)
    T = len(R)

    def hvar(h: int) -> np.ndarray:
        sub = R[-min(h, T) :]
        m = M[-min(h, T) :]
        cnt = m.sum(axis=0)
        ss = np.sum(np.where(m, sub, 0.0) ** 2, axis=0)
        med = float(np.nanmedian(np.where(cnt >= 3, ss / np.maximum(cnt, 1), np.nan)))
        if not np.isfinite(med) or med <= 0:
            med = 4e-4
        return np.where(cnt >= 5, ss / np.maximum(cnt, 1), med)

    v = np.maximum(0.40 * hvar(20) + 0.35 * hvar(60) + 0.25 * hvar(250), 1e-8)
    return np.diag(v)
