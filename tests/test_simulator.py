"""Unit tests for the simulator: rally semantics and episode traces."""
import random

import numpy as np
import pytest

from src.simulator import arm_means, simulate_rally, run_strategy
from src.strategies import UniformStrategy, make_strategy, make_rng

MATRIX = np.array([
    [0.9, 0.9, 0.9, 0.9, 0.9, 0.9],   # arm 0: server almost never wins
    [0.1, 0.1, 0.1, 0.1, 0.1, 0.1],   # arm 1: server almost always wins
    [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
])


def test_arm_means():
    mu = arm_means(MATRIX)
    assert abs(mu[0] - 0.1) < 1e-12
    assert abs(mu[1] - 0.9) < 1e-12


def test_simulate_rally_rewards():
    rng = random.Random(0)
    rewards = [simulate_rally(1, MATRIX, rng) for _ in range(200)]
    assert all(r in (0, 1) for r in rewards)
    assert sum(rewards) > 150          # arm 1 wins ~90%
    rewards0 = [simulate_rally(0, MATRIX, rng) for _ in range(200)]
    assert sum(rewards0) < 50          # arm 0 wins ~10%


def test_run_strategy_basic_counts():
    rng = random.Random(1)
    strat = UniformStrategy(6, rng)
    res = run_strategy(strat, MATRIX, 600, rng, checkpoint_every=100)
    assert res["final"]["total_rallies"] == 600
    assert sum(res["final"]["pull_counts"]) == 600
    assert len(res["idx"]) == 6
    assert res["idx"] == [100, 200, 300, 400, 500, 600]
    assert len(res["history"]) == 6
    assert res["history"][0]["counts"]


def test_trace_records_requested_range():
    rng = random.Random(2)
    strat = UniformStrategy(6, rng)
    res = run_strategy(strat, MATRIX, 100, rng,
                       checkpoint_every=100, trace_range=(5, 7))
    assert [e["t"] for e in res["trace"]] == [5, 6, 7]
    assert all(e["reward"] in (0, 1) for e in res["trace"])


def test_trace_is_reproducible():
    def run():
        rng = make_rng(42, "thompson")
        strat = make_strategy("thompson", rng)
        res = run_strategy(strat, MATRIX, 50, rng,
                           checkpoint_every=50, trace_range=(10, 20))
        return [(e["arm"], e["profile"], e["reward"]) for e in res["trace"]]

    assert run() == run()


def test_pseudo_regret_matches_pull_counts_exactly():
    # Exact identity: pseudo-regret is the sum over arms of
    # (mu* - mu_a) * pulls_a.  Any drift here means the accounting broke.
    rng = random.Random(3)
    strat = UniformStrategy(6, rng)
    res = run_strategy(strat, MATRIX, 1000, rng, checkpoint_every=1000)
    mu = arm_means(MATRIX)
    mu_star = float(mu.max())
    expected = sum(c * (mu_star - mu[a])
                   for a, c in enumerate(res["final"]["pull_counts"]))
    assert abs(res["final"]["total_pseudo_regret"] - expected) < 1e-6
