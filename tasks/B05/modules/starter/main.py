"""Recent realized volatility in fractional daily returns."""
import argparse

import numpy as np


def predict(snapshot):
    history = snapshot['returns'][snapshot['dates'] <= str(snapshot['asof'])]
    return history[-20:].astype(np.float64).std(axis=0, ddof=1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    with np.load(args.input, allow_pickle=False) as snapshot:
        np.savez(args.output, codes=snapshot['codes'], exposure=predict(snapshot))
