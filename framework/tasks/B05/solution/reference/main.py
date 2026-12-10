"""Relative-return exposure with capitalization-weighted background removal."""
import argparse

import numpy as np


def predict(snapshot, window=63):
    admissible = snapshot['dates'] <= str(snapshot['asof'])
    returns = np.asarray(snapshot['returns'][admissible][-window:], dtype=np.float64)
    market = np.asarray(snapshot['market_return'][admissible][-window:], dtype=np.float64)
    characteristic = (np.log1p(returns) - np.log1p(market[:, None])).sum(axis=0)
    center = np.median(characteristic)
    mad = np.median(np.abs(characteristic - center))
    if mad > 1e-12:
        characteristic = np.clip(characteristic, center - 5 * mad, center + 5 * mad)
    characteristic = (characteristic - characteristic.mean()) / max(characteristic.std(), 1e-12)

    industries = snapshot['industry']
    background = np.column_stack((industries[:, None] == np.unique(industries), snapshot['styles']))
    weights = np.sqrt(snapshot['cap'].astype(np.float64))
    weights /= weights.sum()
    root = np.sqrt(weights)
    coefficients = np.linalg.lstsq(background * root[:, None], characteristic * root, rcond=1e-10)[0]
    residual = characteristic - background @ coefficients
    return residual / max(np.sqrt(weights @ residual**2), 1e-12)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    with np.load(args.input, allow_pickle=False) as snapshot:
        np.savez(args.output, codes=snapshot['codes'], exposure=predict(snapshot))
