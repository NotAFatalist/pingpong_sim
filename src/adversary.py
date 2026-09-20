"""Non-stationary environment: the receiver adapts to the server's habits.

In the stationary study the payoff of serve type ``i`` is
``mu_i = 1 - mean_j M[i, j]`` - a constant.  A receiver that *reads* the server
breaks that: it concentrates its anticipation on whichever serve it has seen
most often, so the column weights ``q_t(j)`` move with the server's own choices
and the payoff becomes

    mu_i(t) = 1 - sum_j q_t(j) * M[i, j]

This module builds that environment and runs strategies through it.  It is the
mechanism behind the project's central claim: serve selection is only a
stationary bandit problem against an opponent that never learns.
"""
from collections import deque

import numpy as np

from .strategies import ADVERSARIAL_ORDER, make_strategy, make_rng


class AdaptiveReceiver:
    """Tracks the server's serve choices and anticipates the most frequent one."""

    def __init__(self, n_arms=6, adaptation=0.6, memory=40, window=30):
        self.n_arms = n_arms
        self.adaptation = float(adaptation)
        self.memory = int(memory)
        self.counts = np.zeros(n_arms)
        self.recent = deque(maxlen=window)
        self.reads = 0
        self.hits = 0

    def observe(self, arm):
        self.counts[int(arm)] += 1
        self.recent.append(int(arm))

    def distribution(self):
        """q_t(j): the receiver's anticipation weights over the six serve types."""
        uniform = np.full(self.n_arms, 1.0 / self.n_arms)
        if not self.recent or self.adaptation <= 0:
            return uniform
        hot = np.zeros(self.n_arms)
        for arm, weight in zip(*np.unique(list(self.recent), return_counts=True)):
            hot[arm] = weight
        hot = hot / hot.sum()
        return (1.0 - self.adaptation) * uniform + self.adaptation * hot

    def payoff(self, matrix):
        """Current true win probability of each serve type for the server."""
        return 1.0 - self.distribution() @ matrix.T

    def tick_read(self, expected, actual):
        if expected is not None:
            self.reads += 1
            self.hits += 1 if expected == actual else 0

    def accuracy(self):
        return (self.hits / self.reads) if self.reads else 0.0


def run_adaptive(strategy, matrix, n_rallies, rng, adaptation=0.6,
                 checkpoint_every=1000):
    """Play ``n_rallies`` against an adapting receiver.

    Returns the same convergence arrays as :func:`src.simulator.run_strategy`
    plus the dynamic-oracle regret, i.e. the regret measured against the best
    serve *given the receiver's current reading* - the honest reference when
    the environment moves.
    """
    n_arms = matrix.shape[0]
    receiver = AdaptiveReceiver(n_arms=n_arms, adaptation=adaptation)
    static_mu = 1.0 - matrix.mean(axis=1)
    static_best = float(static_mu.max())

    cum_reward = 0
    cum_static_regret = 0.0
    cum_dynamic_regret = 0.0
    idx, win_rate, static_regret, dynamic_regret = [], [], [], []

    for t in range(1, n_rallies + 1):
        mu_t = receiver.payoff(matrix)
        arm = strategy.select()
        expected = int(np.argmax(receiver.distribution()))
        receiver.observe(arm)
        receiver.tick_read(expected, arm)

        profile = rng.randrange(matrix.shape[1])
        p_return = float(matrix[arm, profile])
        reward = 1 if rng.random() < (1.0 - p_return) else 0
        strategy.update(arm, reward)

        cum_reward += reward
        cum_static_regret += (static_best - static_mu[arm])
        cum_dynamic_regret += (float(mu_t.max()) - float(mu_t[arm]))

        if t % checkpoint_every == 0:
            idx.append(t)
            win_rate.append(cum_reward / t)
            static_regret.append(cum_static_regret)
            dynamic_regret.append(cum_dynamic_regret)

    final = {
        "win_rate": cum_reward / n_rallies,
        "static_oracle": static_best,
        "static_regret": cum_static_regret,
        "dynamic_regret": cum_dynamic_regret,
        "best_arm": int(np.argmax(strategy.counts)),
        "pull_counts": [int(c) for c in strategy.counts],
        "pull_share": [c / max(1, sum(strategy.counts)) for c in strategy.counts],
        "receiver_read_accuracy": receiver.accuracy(),
    }
    return {"idx": idx, "win_rate": win_rate, "static_regret": static_regret,
            "dynamic_regret": dynamic_regret, "final": final}


def compare_strategies(matrix, n_rallies, seed, adaptation=0.6,
                       checkpoint_every=1000, names=None):
    """Run every stationary and non-stationary strategy through the adapting receiver."""
    names = names or list(ADVERSARIAL_ORDER)
    out = {}
    for k, name in enumerate(names):
        rng = make_rng(seed + 31 * (k + 1), "thompson")   # independent stream per run
        strat = make_strategy(name, rng)
        res = run_adaptive(strat, matrix, n_rallies, rng,
                           adaptation=adaptation, checkpoint_every=checkpoint_every)
        out[name] = res
    return out
