"""Precision hedge, next-month Gaussian loss and constrained GMV evaluation."""
import json
from pathlib import Path
import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from protocol import validate_covariance
from estimators import textbook_lw_cov, diagonal_har_shadow
from panel import snapshot


class EvaluationDataUnavailable(RuntimeError):
    """The evaluation data do not support an official reward."""
    def __init__(self, reason, **details):
        self.receipt = dict(status="evaluation_data_unavailable", reason=reason,
                            platform_reward=None, **details)
        super().__init__(json.dumps(self.receipt, sort_keys=True))


def observed_loss_parts(covariance, returns, full_factor=None):
    """Mean per-observed-name Gaussian marginal loss over sessions with observations."""
    covariance = np.asarray(covariance, dtype=float)
    returns = np.asarray(returns, dtype=float)
    if returns.ndim != 2 or not len(returns) or covariance.shape != (returns.shape[1], returns.shape[1]):
        raise ValueError("Incompatible covariance and return panel dimensions")
    if not np.isfinite(covariance).all() or not np.allclose(covariance, covariance.T, rtol=1e-10, atol=1e-14):
        raise ValueError("Expected a finite symmetric covariance after the native SPD check")

    masks, groups = np.unique(np.isfinite(returns), axis=0, return_inverse=True)
    total_logdet = total_quadratic = 0.0
    observed_days = 0
    for group, mask in enumerate(masks):
        columns = np.flatnonzero(mask)
        if not len(columns):
            continue
        rows = returns[groups == group][:, columns]
        if len(columns) == covariance.shape[0] and full_factor is not None:
            factor, lower = full_factor
        else:
            marginal = covariance[np.ix_(columns, columns)]
            factor, lower = cho_factor(marginal, lower=True, check_finite=False)
        # A Cholesky factor from cho_factor stores meaningful entries on one side.
        whitened = solve_triangular(factor, rows.T, lower=lower, trans=0 if lower else 1, check_finite=False)
        logdet = 2.0 * np.log(np.diag(factor)).sum()
        total_logdet += len(rows) * logdet / len(columns)
        total_quadratic += np.square(whitened).sum() / len(columns)
        observed_days += len(rows)
    if not observed_days:
        raise EvaluationDataUnavailable("no_observed_return_in_month", scheduled_sessions=len(returns))
    if not np.isfinite(total_logdet) or not np.isfinite(total_quadratic):
        raise EvaluationDataUnavailable('nonfinite_observed_marginal_loss',observed_days=observed_days)
    return float(total_logdet / observed_days), float(total_quadratic / observed_days)


def observed_month_loss(covariance, returns, full_factor=None):
    return sum(observed_loss_parts(covariance, returns, full_factor))


def month_result(s,cov,realized,market,*,constructed_ablation=False,post_exit=None):
    if not constructed_ablation:
        cov = validate_covariance(s,s["codes"],cov)
    obs = np.isfinite(realized)
    R = np.where(obs,realized,0.).astype(float)
    n = R.shape[1]
    fact = cho_factor(cov,lower=True,check_finite=False)
    K = cho_solve(fact,np.eye(n),check_finite=False)
    hedged = R @ K
    logdet, quadratic = observed_loss_parts(cov, realized, full_factor=fact)
    residual = hedged/np.diag(K)
    continuing_targets = obs if post_exit is None else obs & ~post_exit
    G = np.equal.outer(s["industry"],np.unique(s["industry"])).astype(float)
    b = s["benchmark_weights"]
    KG = K @ G
    target = G.T @ b
    w = KG @ np.linalg.solve(G.T @ KG,target)
    return dict(date=str(s["asof"]), year=str(np.datetime64(str(s["asof"]),"M")+np.timedelta64(1,'M'))[:4],
                n=n, loss=logdet+quadratic, logdet=logdet, quadratic=quadratic,
                observed_names_by_session=obs.sum(axis=1).tolist(), residual_ss=float((residual[obs]**2).sum()),
                target_ss=float((R**2).sum()), observations=int(obs.sum()),days=len(R),
                continuing_residual_ss=float(np.square(residual[continuing_targets]).sum()),
                continuing_target_ss=float(np.square(R[continuing_targets]).sum()),
                payoff=R@w,benchmark=R@b,market=market, gross=float(abs(w).sum()),
                largest=float(abs(w).max()),sum_squares=float(w@w),
                sector_error=float(abs(G.T@w-target).max()))


def sharpe(r):
    sd = r.std(ddof=1) if len(r)>=2 else 0.
    return float(np.sqrt(252)*r.mean()/sd) if sd>1e-12 else 0.


def summarize(rows,base):
    if not rows or [r["date"] for r in rows]!=[r["date"] for r in base]:
        raise RuntimeError("Unmatched forecast dates")
    p = np.concatenate([r["payoff"] for r in rows])
    bp = np.concatenate([r["payoff"] for r in base])
    b = np.concatenate([r["benchmark"] for r in rows])
    m = np.concatenate([r["market"] for r in rows])
    finite = np.isfinite(m)
    stress = finite & (m < -.012)
    denom = np.square(np.minimum(b[stress],0)).sum()
    metrics = dict(peer_hedge_r2=1-sum(r["residual_ss"] for r in rows)/sum(r["target_ss"] for r in rows),
                   qlike_loss=float(np.mean([r["loss"] for r in rows])),
                   gmv_sharpe_gain=sharpe(p)-sharpe(bp))
    diagnostics = dict(sharpe=sharpe(p),baseline_sharpe=sharpe(bp),
            mean_gross=float(np.mean([r["gross"] for r in rows])),peak_gross=max(r["gross"] for r in rows),
            largest_absolute_weight=max(r["largest"] for r in rows),
            mean_sum_squared_weights=float(np.mean([r["sum_squares"] for r in rows])),
            max_sector_error=max(r["sector_error"] for r in rows),
            realized_beta=float(np.cov(p[finite],m[finite])[0,1]/m[finite].var(ddof=1)) if m[finite].size>1 and m[finite].var()>0 else None,
            sector_minvar_vred=float(1-(p@p)/(b@b)) if b@b>0 else None,
            stress_tail_vred=float(1-np.sqrt(np.square(np.minimum(p[stress],0)).sum()/denom)) if denom>0 else None,
            worst_month_hedge_r2=min((1-r["residual_ss"]/r["target_ss"] for r in rows if r["target_ss"]>0),default=None))
    return dict(metrics=metrics,diagnostics=diagnostics)


SCORE_POLICY = json.loads(Path(__file__).with_name("scoring.json").read_text())["metrics"]


def scored_summary(result, baseline):
    """Pair native period aggregates before applying each direction, unit and weight."""
    observed = result["metrics"]
    anchor = dict(baseline["metrics"], gmv_sharpe_gain=0.0)
    differences = {k: observed[k] - anchor[k] for k in observed}
    components = {m["key"]: m["direction"] * differences[m["key"]] / m["unit"] for m in SCORE_POLICY}
    objective = sum(m["weight"] * components[m["key"]] for m in SCORE_POLICY)
    controls = dict.fromkeys(differences, 0.0)
    terms = {m['key']:m['weight']*components[m['key']] for m in SCORE_POLICY}
    scoring = dict(observed=observed, anchor=anchor, preweight=components, terms=terms,
                   metrics=differences, matched_control_metrics=controls, objective_composite=objective)
    return dict(metrics=differences, matched_control_metrics=controls,
                diagnostics={**result["diagnostics"], "scoring":scoring})


def measured_windows(a, pairs):
    windows = []
    target_ss = 0.0
    for t,e in pairs:
        s,ix=snapshot(a,t)
        data=a["returns"][t+1:e+1,ix]
        market=a["benchmark_daily_return"][t+1:e+1]
        observed = np.isfinite(data)
        if not observed.any():
            raise EvaluationDataUnavailable("no_observed_return_in_month", origin=str(s["asof"]),
                                            scheduled_sessions=len(data), observed_sessions=0)
        target_ss += float(np.square(data[observed].astype(float)).sum())
        exited = np.logical_or.accumulate(~a['member'][t+1:e+1,ix], axis=0)
        coverage = dict(session_dates=a['dates'][t+1:e+1].tolist(),
                        missing_cells=int((~observed).sum()), zero_marked_cells=int((~observed).sum()),
                        observed_zero_returns=int((data == 0).sum()), observed_total_losses=int((data == -1).sum()),
                        exited_names=int(exited[-1].sum()), post_exit_observed_cells=int((exited & observed).sum()),
                        post_exit_missing_cells=int((exited & ~observed).sum()))
        windows.append((s, data, market, coverage, exited))
    if not windows:
        raise EvaluationDataUnavailable("no_common_holding_month")
    if not np.isfinite(target_ss) or target_ss <= 0:
        raise EvaluationDataUnavailable("no_pooled_hedge_target_variation")
    return windows


def replay(a,pairs,predict,*,windows=None):
    rows,base,diag,fixed_margins=[],[],[],[]
    if windows is None:
        windows = measured_windows(a, pairs)
    for s,data,market,coverage,exited in windows:
        anchor = textbook_lw_cov(s)
        forecast = predict(s)
        scale = np.sqrt(np.diag(forecast) / np.diag(anchor))
        for cov,collection in ((forecast,rows),(anchor,base),(diagonal_har_shadow(s),diag),
                               (anchor*np.outer(scale,scale),fixed_margins)):
            collection.append(month_result(s,cov,data,market,constructed_ablation=collection is fixed_margins,post_exit=exited))
    baseline=summarize(base,base)
    out=scored_summary(summarize(rows,base),baseline)
    out["by_year"]={}
    for year in sorted({r["year"] for r in rows}):
        selected=[r for r in rows if r["year"]==year]
        matched=[r for r in base if r["year"]==year]
        if sum(row["target_ss"] for row in matched) <= 0:
            out["by_year"][year] = dict(valid=False, reason="no_target_variation")
            continue
        annual_baseline=summarize(matched,matched)
        out["by_year"][year]=scored_summary(summarize(selected,matched),annual_baseline)
        year_diag=[r for r in diag if r['year']==year]
        out['by_year'][year]['diagnostics']['diagonal']=scored_summary(summarize(year_diag,matched),annual_baseline)
    out["diagnostics"]["constant_correlation"]=scored_summary(baseline,baseline)
    out["diagnostics"]["diagonal"]=scored_summary(summarize(diag,base),baseline)
    out["diagnostics"]["baseline_correlation_at_forecast_variances"]=scored_summary(summarize(fixed_margins,base),baseline)
    out['diagnostics']['payoff_convention'] = 'Gross marked payoffs; missing legs zero-marked only for hedges and GMV.'
    remaining_ss=sum(row['continuing_target_ss'] for row in rows)
    out['diagnostics']['peer_r2_excluding_post_exit_targets']={label:1-sum(row['continuing_residual_ss'] for row in series)/remaining_ss if remaining_ss else None
                                                              for label,series in [('forecast',rows),('baseline',base)]}
    out.update(valid=True,coverage=dict(months=len(rows),sessions=sum(r["days"] for r in rows),
        qlike_days=sum(sum(count > 0 for count in r["observed_names_by_session"]) for r in rows),
        qlike_empty_sessions=sum(sum(count == 0 for count in r["observed_names_by_session"]) for r in rows),
        observed_stock_days=sum(r["observations"] for r in rows),min_names=min(r["n"] for r in rows),max_names=max(r["n"] for r in rows)),
        periods=[{**window[3], **{k:r[k] for k in ("date","n","days","observations","observed_names_by_session","gross","largest","sector_error","loss","logdet","quadratic","residual_ss","target_ss")},
                  "baseline":{k:control[k] for k in ('residual_ss','target_ss','loss','logdet','quadratic')},
                  "peer_hedge_r2":1-r["residual_ss"]/r["target_ss"] if r["target_ss"]>0 else None}
                 for window,r,control in zip(windows,rows,base,strict=True)])
    return out
