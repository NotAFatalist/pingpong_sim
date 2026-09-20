"""Serve-selection strategies (multi-armed bandit algorithms).

All strategies expose the same tiny interface:

    strat.select()            -> index of the arm (serve type) to play
    strat.update(arm, reward) -> feed back the observed reward (0/1)

Rewards are Bernoulli: 1 if the server wins the rally, else 0.

Seeding
-------
The module owns the only sanctioned way to build a strategy together with its
random stream, :func:`strategy_seed` / :func:`make_rng` / :func:`make_strategy`.
Every entry point (``run_simulation.py``, ``visualize_rally.py``,
``visualize_learning.py``, ``run_match_simulation.py``) goes through them, which
is what makes "episode 7 314 of strategy X under seed 42" the *same* episode
everywhere.  :func:`env_rng` builds the common-random-numbers stream used for
paired comparisons.
"""
import math
import random

from . import config as C

# Canonical order of the four strategies.  The index in this tuple fixes the
# random stream of a strategy, so the order is part of the reproducibility
# contract and must not be changed.
STRATEGY_ORDER = ("uniform", "epsilon_greedy", "ucb1", "thompson")

# Strategies that exist for the non-stationary experiment (adaptive opponent).
# They receive their own streams after the four canonical ones.
ADAPTIVE_STRATEGIES = ("exp3", "discounted_ucb", "sliding_ts")
ADVERSARIAL_ORDER = STRATEGY_ORDER + ADAPTIVE_STRATEGIES


def strategy_seed(seed, name):
    """Seed of the strategy-local stream for ``name``."""
    try:
        k = ADVERSARIAL_ORDER.index(name)
    except ValueError as exc:  # pragma: no cover - defensive
        raise ValueError(f"unknown strategy {name!r}") from exc
    return int(seed) + C.STRATEGY_SEED_STRIDE * (k + 1)


def make_rng(seed, name):
    """Strategy-local ``random.Random`` stream (exploration draws live here)."""
    return random.Random(strategy_seed(seed, name))


def env_rng(seed):
    """Environment stream shared by *all* strategies (common random numbers).

    One draw of the reception profile and one uniform draw per rally, always in
    that order, independent of the arm a strategy picks.  Feeding the same
    ``env_rng(seed)`` to several :func:`src.simulator.run_strategy` calls makes
    rally ``t`` face the same receiver in every run, which is exactly the
    "same random numbers" device used for paired comparisons.
    """
    return random.Random(int(seed) + C.ENV_SEED_OFFSET)


def make_strategy(name, rng, n_arms=6, epsilon=C.EPSILON, c=C.UCB_C):
    """Build the strategy called ``name`` bound to the stream ``rng``."""
    if name == "uniform":
        return UniformStrategy(n_arms, rng)
    if name == "epsilon_greedy":
        return EpsilonGreedy(n_arms, rng, epsilon=epsilon)
    if name == "ucb1":
        return UCB1(n_arms, rng, c=c)
    if name == "thompson":
        return ThompsonSampling(n_arms, rng)
    if name == "exp3":
        return EXP3(n_arms, rng)
    if name == "discounted_ucb":
        return DiscountedUCB(n_arms, rng)
    if name == "sliding_ts":
        return SlidingWindowTS(n_arms, rng)
    raise ValueError(f"unknown strategy {name!r}")


class UniformStrategy:
    """Baseline: pick a serve type uniformly at random every rally."""

    name = "uniform"

    def __init__(self, n_arms, rng):
        self.n_arms = n_arms
        self.rng = rng
        self.counts = [0] * n_arms

    def select(self):
        return self.rng.randrange(self.n_arms)

    def update(self, arm, reward):
        self.counts[arm] += 1


class EpsilonGreedy:
    """Exploit the empirical best arm, explore uniformly with prob. epsilon."""

    name = "epsilon_greedy"

    def __init__(self, n_arms, rng, epsilon=0.1):
        self.n_arms = n_arms
        self.rng = rng
        self.epsilon = epsilon
        self.counts = [0] * n_arms
        self.sums = [0.0] * n_arms

    def _best(self):
        means = [self.sums[a] / self.counts[a] if self.counts[a] else 0.0
                 for a in range(self.n_arms)]
        best_val = max(means)
        best = [a for a in range(self.n_arms) if abs(means[a] - best_val) < 1e-12]
        return self.rng.choice(best)

    def select(self):
        if self.rng.random() < self.epsilon:
            return self.rng.randrange(self.n_arms)
        return self._best()

    def update(self, arm, reward):
        self.counts[arm] += 1
        self.sums[arm] += reward


class UCB1:
    """Upper Confidence Bound: mean + c * sqrt(ln t / n_a)."""

    name = "ucb1"

    def __init__(self, n_arms, rng, c=math.sqrt(2)):
        self.n_arms = n_arms
        self.rng = rng
        self.c = c
        self.counts = [0] * n_arms
        self.sums = [0.0] * n_arms
        self.t = 0

    def select(self):
        # play each arm once first
        for a in range(self.n_arms):
            if self.counts[a] == 0:
                return a
        logt = math.log(self.t)
        best_val = -1.0
        best = []
        for a in range(self.n_arms):
            mean = self.sums[a] / self.counts[a]
            val = mean + self.c * math.sqrt(logt / self.counts[a])
            if val > best_val + 1e-12:
                best_val = val
                best = [a]
            elif abs(val - best_val) <= 1e-12:
                best.append(a)
        return self.rng.choice(best)

    def update(self, arm, reward):
        self.counts[arm] += 1
        self.sums[arm] += reward
        self.t += 1


class ThompsonSampling:
    """Beta-Bernoulli Thompson sampling."""

    name = "thompson"

    def __init__(self, n_arms, rng):
        self.n_arms = n_arms
        self.rng = rng
        self.alpha = [1.0] * n_arms
        self.beta = [1.0] * n_arms
        self.counts = [0] * n_arms

    def select(self):
        samples = [self.rng.betavariate(self.alpha[a], self.beta[a])
                   for a in range(self.n_arms)]
        best_val = max(samples)
        best = [a for a in range(self.n_arms) if abs(samples[a] - best_val) < 1e-12]
        return self.rng.choice(best)

    def update(self, arm, reward):
        self.alpha[arm] += reward
        self.beta[arm] += 1 - reward
        self.counts[arm] += 1


class SlidingWindowTS:
    """Thompson sampling over a sliding window of recent rewards.

    The Beta posterior is recomputed from the last ``window`` pulls only, so an
    opponent that changes behaviour is tracked instead of averaged away.
    """

    name = "sliding_ts"

    def __init__(self, n_arms, rng, window=200):
        self.n_arms = n_arms
        self.rng = rng
        self.window = int(window)
        self.samples = []
        self.counts = [0] * n_arms

    def _posterior(self):
        alpha = [1.0] * self.n_arms
        beta = [1.0] * self.n_arms
        for arm, reward in self.samples:
            alpha[arm] += reward
            beta[arm] += 1 - reward
        return alpha, beta

    def select(self):
        alpha, beta = self._posterior()
        draws = [self.rng.betavariate(alpha[a], beta[a]) for a in range(self.n_arms)]
        return draws.index(max(draws))

    def update(self, arm, reward):
        self.samples.append((int(arm), int(reward)))
        if len(self.samples) > self.window:
            self.samples.pop(0)
        self.counts[arm] += 1


class EXP3:
    """Adversarial bandit: exponential weights with explicit exploration.

    Guarantees are against an *adversarial* reward sequence, which is the right
    frame once the receiver starts reacting to the server's choices.
    """

    name = "exp3"

    def __init__(self, n_arms, rng, gamma=0.12):
        self.n_arms = n_arms
        self.rng = rng
        self.gamma = float(gamma)
        self.weights = [1.0] * n_arms
        self.counts = [0] * n_arms

    def _probabilities(self):
        total = sum(self.weights) or 1.0
        return [(1.0 - self.gamma) * w / total + self.gamma / self.n_arms
                for w in self.weights]

    def select(self):
        probs = self._probabilities()
        r = self.rng.random()
        acc = 0.0
        for arm, p in enumerate(probs):
            acc += p
            if r <= acc:
                return arm
        return self.n_arms - 1

    def update(self, arm, reward):
        p = max(self._probabilities()[arm], 1e-9)
        estimate = reward / p
        self.weights[arm] *= math.exp(self.gamma * estimate / self.n_arms)
        peak = max(self.weights)
        if peak > 1e6:                      # keep the numerics sane
            self.weights = [w / peak for w in self.weights]
        self.counts[arm] += 1


class DiscountedUCB:
    """UCB1 with exponential forgetting - tracks a drifting best arm."""

    name = "discounted_ucb"

    def __init__(self, n_arms, rng, c=2.0 ** 0.5, discount=0.995):
        self.n_arms = n_arms
        self.rng = rng
        self.c = float(c)
        self.discount = float(discount)
        self.counts = [0.0] * n_arms
        self.sums = [0.0] * n_arms
        self.t = 0

    def select(self):
        uncounted = [a for a in range(self.n_arms) if self.counts[a] < 1e-9]
        if uncounted:
            return uncounted[0]
        logt = math.log(max(self.t, 2))
        values = [self.sums[a] / self.counts[a]
                  + self.c * math.sqrt(logt / self.counts[a])
                  for a in range(self.n_arms)]
        best = max(values)
        candidates = [a for a, v in enumerate(values) if abs(v - best) < 1e-12]
        return self.rng.choice(candidates)

    def update(self, arm, reward):
        for a in range(self.n_arms):
            self.counts[a] *= self.discount
            self.sums[a] *= self.discount
        self.counts[arm] += 1.0
        self.sums[arm] += reward
        self.t += 1
        if sum(self.counts) > 1e7:          # renormalise to avoid underflow
            scale = max(self.counts)
            self.counts = [c / scale for c in self.counts]
            self.sums = [s / scale for s in self.sums]


def make_strategies():
    """Return the ordered list of (name, factory) used by the experiment."""
    return [
        ("uniform", lambda r: UniformStrategy(6, r)),
        ("epsilon_greedy", lambda r: EpsilonGreedy(6, r, epsilon=0.1)),
        ("ucb1", lambda r: UCB1(6, r)),
        ("thompson", lambda r: ThompsonSampling(6, r)),
    ]
