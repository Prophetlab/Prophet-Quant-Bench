"""Daily covariance estimator:
Dynamic Volatility-Standardized (DCC) + Intraday Parkinson Range HAR + RMT Factor + Industry/Sparse Residual Precision Network.
"""
from __future__ import annotations
import numpy as np


def forecast_covariance(
    s: dict,
    hl_corr: float = 126.0,
    ind_res_keep: float = 0.55,
    cross_thresh: float = 0.14,
    eig_floor: float = 0.12,
    range_blend: float = 0.50,
    offdiag_mode: str = "full",
) -> np.ndarray:
    R = np.asarray(s["returns"], dtype=np.float64)
    A = np.asarray(s["amplitude"], dtype=np.float64)
    M = np.isfinite(R)
    T, n = R.shape

    X2 = np.where(M, R ** 2, np.nan)
    okA = np.isfinite(A) & (A > 0)
    P2 = np.where(okA, (np.log1p(np.where(okA, A, 0.0)) ** 2) / (4.0 * np.log(2.0)), np.nan)

    def hmean(arr: np.ndarray, h: int) -> np.ndarray:
        sub = arr[-min(h, T) :]
        cnt = np.isfinite(sub).sum(axis=0)
        return np.where(cnt >= 3, np.nansum(sub, axis=0) / np.maximum(cnt, 1), np.nan)

    v_ret = 0.50 * hmean(X2, 10) + 0.30 * hmean(X2, 42) + 0.20 * hmean(X2, 250)
    v_rng = 0.55 * hmean(P2, 10) + 0.30 * hmean(P2, 42) + 0.15 * hmean(P2, 250)

    med_r = float(np.nanmedian(v_ret))
    if not np.isfinite(med_r) or med_r <= 0:
        med_r = 4e-4
    v_ret = np.where(np.isfinite(v_ret), v_ret, med_r)
    ratio = float(np.nanmedian(v_ret / np.maximum(v_rng, 1e-12)))
    if not np.isfinite(ratio) or ratio <= 0:
        ratio = 1.0
    v_rng = np.where(np.isfinite(v_rng), v_rng * ratio, v_ret)

    sig2 = (1.0 - range_blend) * v_ret + range_blend * v_rng
    ind = np.asarray(s["industry"], dtype=np.int32)
    for g in np.unique(ind):
        m = ind == g
        if int(m.sum()) > 2:
            sig2[m] = 0.85 * sig2[m] + 0.15 * float(np.median(sig2[m]))
    sd = np.sqrt(np.maximum(sig2, 1e-7))

    if offdiag_mode == "diagonal":
        return np.diag(sd ** 2)

    # DCC session devolatilization: divide each day t by cross-sectional market volatility
    mkt_v = np.sqrt(np.nanmean(X2, axis=1, keepdims=True) + 1e-8)
    Z = np.where(M, R / mkt_v, 0.0)
    z_sd = np.sqrt(np.maximum(np.sum(Z ** 2, axis=0) / np.maximum(M.sum(axis=0), 1), 1e-8))
    Z = np.clip(Z / z_sd[None, :], -3.5, 3.5) * M

    w = (0.5 ** (1.0 / float(hl_corr))) ** np.arange(T - 1, -1, -1)
    WZ = np.sqrt(w[:, None]) * Z
    WM = np.sqrt(w[:, None]) * M.astype(np.float64)
    C_emp = (WZ.T @ WZ) / np.maximum(WM.T @ WM, 1e-6)
    C_emp = 0.5 * (C_emp + C_emp.T)
    np.fill_diagonal(C_emp, 1.0)

    if offdiag_mode == "constant_corr":
        rbar = float(C_emp.sum() - n) / max(n * (n - 1), 1)
        C_cc = 0.50 * C_emp + 0.50 * (np.full((n, n), rbar) + (1.0 - rbar) * np.eye(n))
        ev, V = np.linalg.eigh(C_cc)
        C_cc = (V * np.maximum(ev, 0.05)) @ V.T
        d = np.sqrt(np.diag(C_cc))
        C_cc = C_cc / np.outer(d, d)
        Sig = C_cc * np.outer(sd, sd)
        return 0.5 * (Sig + Sig.T)

    # Marchenko-Pastur RMT factor block + structured industry & sparse cross-industry residual graph
    ev, V = np.linalg.eigh(C_emp)
    lp = (1.0 + np.sqrt(n / float(T))) ** 2
    k = max(int(np.sum(ev > lp)), 3)
    V_k = V[:, -k:]
    ev_k = ev[-k:]
    C_fac = (V_k * ev_k) @ V_k.T
    R_res = C_emp - C_fac

    same = (ind[:, None] == ind[None, :]).astype(np.float64)
    R_clean = (
        ind_res_keep * R_res * same
        + np.sign(R_res) * np.maximum(np.abs(R_res) - cross_thresh, 0.0) * (1.0 - same) * 0.40
    )
    C_tot = C_fac + R_clean
    np.fill_diagonal(C_tot, 1.0)
    ev2, V2 = np.linalg.eigh(C_tot)
    C_tot = (V2 * np.maximum(ev2, eig_floor)) @ V2.T
    d2 = np.sqrt(np.maximum(np.diag(C_tot), 1e-12))
    C_tot = C_tot / np.outer(d2, d2)
    Sig = C_tot * np.outer(sd, sd)
    return 0.5 * (Sig + Sig.T)
