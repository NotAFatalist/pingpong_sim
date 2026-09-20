"""Unit tests for the match-level simulation."""
import random

import numpy as np
import pytest

from src import config as C
from src.match import simulate_game, run_match_study
from src.strategies import make_strategy, make_rng


def test_game_ends_by_rules():
    rng = random.Random(0)
    for i in range(50):
        strat = make_strategy("thompson", random.Random(i))
        g = simulate_game(strat, np.full((6, 6), 0.5), rng)
        hi = max(g["score_a"], g["score_b"])
        assert hi >= C.MATCH_POINTS_TO_WIN
        assert abs(g["score_a"] - g["score_b"]) >= C.MATCH_WIN_BY


def test_serve_win_rate_matches_matrix():
    # On a constant matrix the server wins 1 - p = 0.75 of their own serves,
    # whatever arm the strategy picks.
    matrix = np.full((6, 6), 0.25)
    strat = make_strategy("uniform", random.Random(0))
    rng = random.Random(11)
    serves = 0
    wins = 0.0
    for _ in range(200):
        g = simulate_game(strat, matrix, rng)
        serves += g["a_serve_points"]
        wins += g["a_serve_win_rate"] * g["a_serve_points"]
    assert serves > 0
    assert abs(wins / serves - 0.75) < 0.05


def test_game_is_even_against_uniform_opponent():
    # Perfectly symmetric model: neither side has an edge, so the game win
    # probability sits around 1/2 for every strategy.
    matrix = np.full((6, 6), 0.5)
    res = run_match_study(matrix, 300, seed=42)
    for name, r in res.items():
        assert 0.35 <= r["game_win_prob"] <= 0.65, name


def test_match_study_returns_all_strategies():
    matrix = np.full((6, 6), 0.5)
    res = run_match_study(matrix, 20, seed=42)
    assert set(res) == {"uniform", "epsilon_greedy", "ucb1", "thompson"}
    for name, r in res.items():
        assert 0.0 <= r["game_win_prob"] <= 1.0
        assert r["game_win_ci95"][0] <= r["game_win_prob"] <= r["game_win_ci95"][1]


def test_match_study_deterministic():
    matrix = np.full((6, 6), 0.4)
    a = run_match_study(matrix, 30, seed=7)
    b = run_match_study(matrix, 30, seed=7)
    assert a == b
