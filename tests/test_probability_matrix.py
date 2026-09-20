"""Unit tests for the probability matrix module."""
import numpy as np
import pytest

from src import config as C
from src.probability_matrix import generate_matrix


def test_matrix_shape_and_bounds():
    m = generate_matrix(seed=C.SEED)
    assert m.shape == (C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES)
    assert m.min() >= C.PROB_MIN
    assert m.max() <= C.PROB_MAX


def test_matrix_deterministic():
    a = generate_matrix(seed=42)
    b = generate_matrix(seed=42)
    assert np.array_equal(a, b)


def test_matrix_changes_with_seed():
    a = generate_matrix(seed=42)
    b = generate_matrix(seed=43)
    assert not np.array_equal(a, b)


def test_known_values_seed42():
    # Regression guard: the published study runs seed 42; its first row must
    # stay stable so the committed results stay reproducible.
    m = generate_matrix(seed=42)
    assert abs(m[0, 0] - 0.7418) < 1e-9
    assert abs(mu_of(m)[4] - 0.5292333333333334) < 1e-9


def mu_of(m):
    from src.simulator import arm_means
    return arm_means(m)
