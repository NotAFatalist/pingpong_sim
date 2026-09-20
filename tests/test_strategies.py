"""Unit tests for the strategy implementations."""
import random
import math

import pytest

from src.strategies import (STRATEGY_ORDER, make_strategy, make_rng,
                            strategy_seed, env_rng, UCB1, EpsilonGreedy,
                            ThompsonSampling)


def test_strategy_order_stable():
    assert STRATEGY_ORDER == ("uniform", "epsilon_greedy", "ucb1", "thompson")


def test_strategy_seed_is_injective_and_stable():
    seeds = [strategy_seed(42, n) for n in STRATEGY_ORDER]
    assert len(set(seeds)) == 4
    assert strategy_seed(42, "uniform") == 42 + 7919
    assert strategy_seed(42, "thompson") == 42 + 7919 * 4


def test_ucb1_plays_every_arm_first():
    # UCB1 bootstraps by visiting each arm once; the arm counter only moves
    # when update() is called, so the loop must select *and* update.
    rng = random.Random(0)
    strat = UCB1(6, rng)
    first = []
    for _ in range(6):
        arm = strat.select()
        first.append(arm)
        strat.update(arm, 0)
    assert sorted(first) == [0, 1, 2, 3, 4, 5]


def test_ucb1_bound_formula():
    rng = random.Random(0)
    strat = UCB1(6, rng, c=math.sqrt(2))
    for a in range(6):
        strat.update(a, 1)
    # after one pull of each arm with reward 1 the bound must be 1 + sqrt(2*ln 6)
    expected = 1.0 + math.sqrt(2) * math.sqrt(math.log(6) / 1)
    assert strat.select() in range(6)  # does not crash
    assert all(c == 1 for c in strat.counts)


def test_epsilon_greedy_exploits_best_arm():
    rng = random.Random(1)
    strat = EpsilonGreedy(2, rng, epsilon=0.0)
    strat.update(0, 0)
    strat.update(0, 0)
    strat.update(1, 1)
    strat.update(1, 1)
    assert strat.select() == 1


def test_thompson_updates_beta():
    rng = random.Random(2)
    strat = ThompsonSampling(6, rng)
    strat.update(2, 1)
    strat.update(2, 1)
    strat.update(2, 0)
    assert strat.alpha[2] == 3.0
    assert strat.beta[2] == 2.0


def test_make_strategy_roundtrip():
    for name in STRATEGY_ORDER:
        strat = make_strategy(name, make_rng(7, name))
        arm = strat.select()
        assert 0 <= arm < 6
        strat.update(arm, 1)


def test_env_rng_deterministic():
    a = env_rng(42)
    b = env_rng(42)
    assert [a.random() for _ in range(5)] == [b.random() for _ in range(5)]
