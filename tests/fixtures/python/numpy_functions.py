"""Pure numpy functions for testing numpy-aware verification."""

import numpy as np


def lrelu(x: np.ndarray, alpha: float = 0.01) -> np.ndarray:
    """Leaky ReLU activation."""
    return np.where(x > 0, x, alpha * x)


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Sigmoid activation."""
    return 1.0 / (1.0 + np.exp(-x))


def normalize(x: np.ndarray) -> np.ndarray:
    """Normalize array to zero mean, unit variance."""
    mu = np.mean(x)
    std = np.std(x)
    if std == 0:
        return x - mu
    return (x - mu) / std
