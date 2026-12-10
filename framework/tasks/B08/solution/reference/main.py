#!/usr/bin/env python3
"""CLI entrypoint for daily covariance & precision network estimator."""
import argparse
import numpy as np
from network_minvar import forecast_covariance
from correlation_anchor import estimate_constant_corr_lw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    with np.load(args.input, allow_pickle=False) as z:
        s = {k: z[k] for k in z.files}

    structured = forecast_covariance(s)
    anchor = estimate_constant_corr_lw(s)
    scale = np.sqrt(np.diag(structured) / np.diag(anchor))
    cov = .85 * structured + .15 * anchor * np.outer(scale, scale)
    np.savez(args.output, codes=s["codes"], covariance=cov)


if __name__ == "__main__":
    main()
