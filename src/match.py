"""Match-level simulation: a real game to 11 points with serve rotation.

The rally-level study plays isolated rallies.  A real table-tennis game has
structure, and this module puts the bandit inside it:

* the game is played to ``MATCH_POINTS_TO_WIN = 11`` points with a
  two-point lead required (ITTF Law 2.11);
* the serve changes hands every ``MATCH_SERVE_ROTATION = 2`` points, and
  every single point from 10-10 (deuce);
* on the points where our player serves, the serve is chosen by the bandit
  strategy, which keeps learning across points *and* across games;
* on the points where the opponent serves, the opponent picks a serve type
  uniformly and our player's anticipation profile is uniform, so our player
  wins the point with probability ``mean(matrix)`` - the exact symmetric
  counterpart of the rally model.

Assumption (documented in README and docs/ANIMATION.md): the opponent is a
uniform server with no adaptation; the strategy carries its state across
games, i.e. the match study measures a *learned* server over a season of
games, not a fresh strategy per game.
"""
import random

from . import config as C
from .stats import wilson_interval
from .strategies import STRATEGY_ORDER, make_strategy, make_rng, strategy_seed


def simulate_game(strategy, matrix, rng, record=False):
    """Play one game to 11; return the score, the winner and serve stats.

    With ``record=True`` the returned dict also carries ``points``: one entry
    per point in play order, with the serve the server chose, the receiver
    profile, the reception probability and the resulting score.  That is the
    data the match video renders.
    """
    n_profiles = matrix.shape[1]
    n_arms = matrix.shape[0]

    score_a = 0          # our player (the strategy)
    score_b = 0          # the opponent
    server = "A"         # our player serves first (fixed for reproducibility)
    points_since_switch = 0
    a_serve_points = 0
    a_serve_wins = 0
    points = [] if record else None

    while True:
        if server == "A":
            arm = strategy.select()
            profile = rng.randrange(n_profiles)
            p_return = float(matrix[arm, profile])
            a_wins = rng.random() < (1.0 - p_return)
            strategy.update(arm, 1 if a_wins else 0)
            a_serve_points += 1
            a_serve_wins += 1 if a_wins else 0
        else:
            arm = rng.randrange(n_arms)
            profile = rng.randrange(n_profiles)
            p_return = float(matrix[arm, profile])
            a_wins = rng.random() < p_return

        if a_wins:
            score_a += 1
        else:
            score_b += 1

        if record:
            points.append({
                "n": len(points) + 1,
                "server": server,
                "arm": int(arm),
                "profile": int(profile),
                "p_return": p_return,
                "a_wins": bool(a_wins),
                "score_a": score_a,
                "score_b": score_b,
            })

        deuce = (score_a >= C.MATCH_DEUCE_FROM and score_b >= C.MATCH_DEUCE_FROM)
        points_since_switch += 1
        if (deuce and points_since_switch >= 1) or \
           (not deuce and points_since_switch >= C.MATCH_SERVE_ROTATION):
            server = "B" if server == "A" else "A"
            points_since_switch = 0

        if (score_a >= C.MATCH_POINTS_TO_WIN or score_b >= C.MATCH_POINTS_TO_WIN) \
                and abs(score_a - score_b) >= C.MATCH_WIN_BY:
            break

    return {
        "winner": "A" if score_a > score_b else "B",
        "score_a": score_a,
        "score_b": score_b,
        "points": score_a + score_b,
        "a_serve_points": a_serve_points,
        "a_serve_win_rate": (a_serve_wins / a_serve_points) if a_serve_points else 0.0,
        "point_log": points,
    }


def run_match_study(matrix, n_games, seed, strategy_names=None):
    """Estimate the probability of winning a game for each strategy."""
    results = {}
    for name in (strategy_names or STRATEGY_ORDER):
        strat = make_strategy(name, make_rng(seed, name))
        env = random.Random(strategy_seed(seed, name) + 1013)
        wins = 0
        total_points = 0
        for _ in range(n_games):
            game = simulate_game(strat, matrix, env)
            wins += game["winner"] == "A"
            total_points += game["points"]
        lo, hi = wilson_interval(wins, n_games)
        results[name] = {
            "games": int(n_games),
            "wins": int(wins),
            "game_win_prob": wins / n_games,
            "game_win_ci95": [lo, hi],
            "avg_points_per_game": total_points / n_games,
        }
    return results
