"""Generation and persistence of the 6x6 reception-probability matrix.

Semantics of the matrix
-----------------------
`matrix[i, j]` = probability that the receiver successfully returns serve
type `i` when the receiver is in anticipation/read profile `j`.

  * rows    i = 1..6  -> serve type chosen by the server (bandit arm)
  * columns j = 1..6  -> anticipation profile of the receiver

Each rally the receiver uses one anticipation profile; over many rallies the
server's *expected* win probability for arm `i` becomes

    mu_i = 1 - mean_j matrix[i, j]

which is the quantity the bandit strategies try to discover.
"""
import numpy as np
import pandas as pd


def generate_matrix(seed=42, shape=(6, 6), lo=0.2, hi=0.9):
    """Sample a matrix with entries uniform in [lo, hi] and round to 4 dp."""
    rng = np.random.default_rng(seed)
    matrix = rng.uniform(lo, hi, size=shape)
    return np.round(matrix, 4)


def save_matrix(matrix, path):
    """Persist the matrix as CSV with labelled rows/columns."""
    serve_labels = [f"serve_{i + 1}" for i in range(matrix.shape[0])]
    ant_labels = [f"anticip_{j + 1}" for j in range(matrix.shape[1])]
    df = pd.DataFrame(matrix, index=serve_labels, columns=ant_labels)
    df.index.name = "serve_type"
    df.to_csv(path)
    return df


def load_matrix(path):
    """Load a matrix previously written by :func:`save_matrix`."""
    df = pd.read_csv(path, index_col=0)
    return df.to_numpy(dtype=float), list(df.index), list(df.columns)
