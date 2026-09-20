"""Monte-Carlo simulation of table-tennis rallies driven by a strategy.

The rally model is unchanged: the receiver falls into one of
``matrix.shape[1]`` anticipation profiles, the server wins the point iff the
receiver fails to return, i.e. with probability ``1 - matrix[arm, profile]``.

What this module adds on top of the original stand:

* **Episode traces** - ``trace_range=(lo, hi)`` records the rallies ``lo..hi``
  (1-based, inclusive) exactly as they were played, from the *same* RNG stream
  as the run itself.  An episode is therefore reproducible from
  ``(seed, strategy, episode index)`` alone, which is what the rally animation
  replays.
* **Learning snapshots** - at every checkpoint the per-arm state of the
  strategy (pull counts, empirical means, Beta posteriors when present) is
  frozen, giving the learning animation its frames.
* **Paired runs** - ``env`` accepts a shared environment stream so that several
  strategies face the *same* receiver profiles and the same uniform draws
  (common random numbers), which is the variance-reduction device behind the
  paired comparisons in ``run_simulation.py``.
"""
import numpy as np

from . import config as C


def arm_means(matrix):
    """True expected win probability of the server for each serve type.

    The receiver's anticipation profile is drawn uniformly every rally, so
        mu_i = 1 - mean_j matrix[i, j]
    """
    return 1.0 - matrix.mean(axis=1)


def simulate_rally(arm, matrix, rng):
    """Simulate a single rally and return the server reward (1 = point won).

    Steps
    -----
    1. Receiver picks one of the anticipation profiles uniformly at random.
    2. Reception success probability = matrix[arm, profile].
    3. The server wins the point iff the receiver fails to return the serve,
       i.e. with probability 1 - matrix[arm, profile].
    """
    profile = rng.randrange(matrix.shape[1])
    p_return = float(matrix[arm, profile])
    return 1 if rng.random() < (1.0 - p_return) else 0


def _snapshot(strategy, ext_sums, t, win_rate, cum_pseudo, cum_realized):
    """Freeze the per-arm state of a strategy for the learning animation."""
    counts = [int(c) for c in strategy.counts]
    means = [ext_sums[a] / counts[a] if counts[a] else float("nan")
             for a in range(len(counts))]
    snap = {
        "t": int(t),
        "win_rate": win_rate,
        "pseudo_regret": cum_pseudo,
        "realized_regret": cum_realized,
        "counts": counts,
        "means": means,
    }
    alpha = getattr(strategy, "alpha", None)
    beta = getattr(strategy, "beta", None)
    if alpha is not None and beta is not None:
        snap["alpha"] = [float(v) for v in alpha]
        snap["beta"] = [float(v) for v in beta]
    return snap


def run_strategy(strategy, matrix, n_rallies, rng, checkpoint_every=1000,
                 trace_range=None, env=None):
    """Run one strategy for ``n_rallies`` and collect convergence + final metrics.

    Parameters
    ----------
    strategy : object with ``select()`` / ``update(arm, reward)`` / ``counts``
    matrix : (n_arms, n_profiles) array of reception-success probabilities
    n_rallies : number of rallies to play
    rng : strategy-local stream; when ``env is None`` it also feeds the
        environment draws (profile + uniform), preserving the historical
        behaviour and therefore the published numbers.
    checkpoint_every : store convergence points / learning snapshots every N rallies
    trace_range : optional ``(lo, hi)`` 1-based inclusive range of rallies to
        record verbatim for the rally animation
    env : optional shared environment stream (see :func:`src.strategies.env_rng`).
        When given, exactly one ``randrange`` and one ``random`` draw are taken
        from it per rally, in that order, independent of the arm played.
    """
    mu = arm_means(matrix)
    mu_star = float(mu.max())
    n_arms = matrix.shape[0]

    cum_reward = 0
    cum_pseudo_regret = 0.0     # accumulates (mu* - mu_arm): expected regret
    cum_realized_regret = 0.0   # accumulates (mu* - reward): realized regret
    ext_sums = [0.0] * n_arms   # rewards observed per arm, strategy-agnostic

    idx, win_rate, pseudo, realized = [], [], [], []
    history, trace = [], []

    trace_lo, trace_hi = (None, None)
    if trace_range is not None:
        trace_lo, trace_hi = trace_range

    for t in range(1, n_rallies + 1):
        arm = strategy.select()

        if env is not None:
            profile = env.randrange(matrix.shape[1])
            p_return = float(matrix[arm, profile])
            reward = 1 if env.random() < (1.0 - p_return) else 0
        else:
            profile = rng.randrange(matrix.shape[1])
            p_return = float(matrix[arm, profile])
            reward = 1 if rng.random() < (1.0 - p_return) else 0

        strategy.update(arm, reward)

        ext_sums[arm] += reward
        cum_reward += reward
        cum_pseudo_regret += (mu_star - mu[arm])
        cum_realized_regret += (mu_star - reward)

        if trace_lo is not None and trace_lo <= t <= trace_hi:
            trace.append({
                "t": t,
                "arm": int(arm),
                "profile": int(profile),
                "p_return": p_return,
                "reward": int(reward),
                "win_rate": cum_reward / t,
                "pseudo_regret": cum_pseudo_regret,
            })

        if t % checkpoint_every == 0:
            idx.append(t)
            win_rate.append(cum_reward / t)
            pseudo.append(cum_pseudo_regret)
            realized.append(cum_realized_regret)
            history.append(_snapshot(strategy, ext_sums, t,
                                     cum_reward / t, cum_pseudo_regret,
                                     cum_realized_regret))

    counts = strategy.counts
    total = sum(counts)
    final = {
        "total_rallies": int(n_rallies),
        "total_wins": int(cum_reward),
        "win_rate": cum_reward / n_rallies,
        "oracle_win_rate": mu_star,
        "total_pseudo_regret": cum_pseudo_regret,
        "total_realized_regret": cum_realized_regret,
        "avg_pseudo_regret": cum_pseudo_regret / n_rallies,
        "avg_realized_regret": cum_realized_regret / n_rallies,
        "best_arm": int(np.argmax(counts)),
        "best_arm_share": counts[int(np.argmax(counts))] / total,
        "pull_counts": [int(c) for c in counts],
        "pull_share": [c / total for c in counts],
    }
    return {
        "idx": idx,
        "win_rate": win_rate,
        "pseudo_regret": pseudo,
        "realized_regret": realized,
        "final": final,
        "trace": trace,
        "history": history,
    }


def run_paired(matrix, n_rallies, seed, checkpoint_every=None):
    """Run all four strategies against one shared environment stream.

    Every rally ``t`` draws exactly one reception profile and one uniform from
    :func:`src.strategies.env_rng`; each strategy then faces the *same*
    receiver and the same uniform draw, whatever arm it picks.  The returned
    joint outcome tables feed the paired significance tests.

    Returns
    -------
    dict with per-strategy win totals and, for every unordered strategy pair,
    the 2x2 table ``joint[(a, b)][r_a][r_b]`` of joint rally outcomes.
    """
    from .strategies import STRATEGY_ORDER, make_strategy, make_rng, env_rng

    env = env_rng(seed)
    strategies = {name: make_strategy(name, make_rng(seed, name))
                  for name in STRATEGY_ORDER}
    names = list(STRATEGY_ORDER)
    wins = {name: 0 for name in names}
    joint = {(a, b): [[0, 0], [0, 0]] for i, a in enumerate(names)
             for b in names[i + 1:]}

    n_profiles = matrix.shape[1]
    for _ in range(n_rallies):
        profile = env.randrange(n_profiles)
        u = env.random()
        rewards = {}
        for name in names:
            strat = strategies[name]
            arm = strat.select()
            p_return = float(matrix[arm, profile])
            r = 1 if u < (1.0 - p_return) else 0
            strat.update(arm, r)
            wins[name] += r
            rewards[name] = r
        for (a, b), table in joint.items():
            table[rewards[a]][rewards[b]] += 1

    return {
        "n_rallies": int(n_rallies),
        "wins": wins,
        "win_rates": {name: wins[name] / n_rallies for name in names},
        "joint": {f"{a}|{b}": table for (a, b), table in joint.items()},
    }
