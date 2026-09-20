"""Statistical helpers: interval estimates and strategy comparisons.

The study compares four strategies on the same bandit.  Point estimates alone
cannot separate Thompson from UCB1 at 10^6 rallies (the observed gap is well
inside one standard error of the difference), so every comparison here comes
with an interval and an explicit verdict.

* :func:`wilson_interval` - score interval for a Bernoulli proportion.
* :func:`compare_proportions` - two independent proportions (default mode).
* :func:`paired_from_table` - paired comparison from the 2x2 table of joint
  rally outcomes (common-random-numbers mode).
"""
import math
from statistics import NormalDist


def _z_crit(conf):
    """Two-sided critical value of the standard normal for ``conf``."""
    return NormalDist().inv_cdf(1.0 - (1.0 - conf) / 2.0)


def _two_sided_p(z):
    """Two-sided p-value of a standard-normal statistic via erfc."""
    return math.erfc(abs(z) / math.sqrt(2.0))


def wilson_interval(k, n, conf=0.95):
    """Wilson score interval for ``k`` successes out of ``n`` trials."""
    if n <= 0:
        return (0.0, 1.0)
    z = _z_crit(conf)
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def compare_proportions(k1, n1, k2, n2, conf=0.95):
    """Compare two independent proportions.

    Returns a dict with the difference, its confidence interval, the z
    statistic, the two-sided p-value and a verdict string.
    """
    if n1 <= 0 or n2 <= 0:
        raise ValueError("both sample sizes must be positive")
    p1, p2 = k1 / n1, k2 / n2
    diff = p1 - p2
    se = math.sqrt(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2)
    z = diff / se if se > 0 else 0.0
    p_value = _two_sided_p(z)
    zc = _z_crit(conf)
    ci = (diff - zc * se, diff + zc * se) if se > 0 else (diff, diff)
    return {
        "p1": p1,
        "p2": p2,
        "diff": diff,
        "se_diff": se,
        "ci_low": ci[0],
        "ci_high": ci[1],
        "z": z,
        "p_value": p_value,
        "conf": conf,
        "verdict": "different" if p_value < (1.0 - conf) else "indistinguishable",
    }


def paired_from_table(n11, n10, n01, n00, conf=0.95):
    """Paired comparison from the 2x2 table of joint outcomes.

    ``n11`` / ``n00`` - rallies both strategies won / both lost (ties),
    ``n10`` - rallies A won and B lost, ``n01`` - the mirror image.

    The statistic is the paired mean difference with its standard error
    estimated from the discordant pairs (McNemar-style z test).
    """
    n = n11 + n10 + n01 + n00
    if n <= 0:
        raise ValueError("empty table")
    mean_diff = (n10 - n01) / n
    discordant = n10 + n01
    if discordant == 0:
        return {
            "n": n,
            "mean_diff": 0.0,
            "se_diff": 0.0,
            "ci_low": 0.0,
            "ci_high": 0.0,
            "z": 0.0,
            "p_value": 1.0,
            "conf": conf,
            "verdict": "indistinguishable",
        }
    var_diff = discordant / n - mean_diff * mean_diff
    se = math.sqrt(max(var_diff, 0.0) / n)
    z = mean_diff / se if se > 0 else 0.0
    p_value = _two_sided_p(z)
    zc = _z_crit(conf)
    ci = (mean_diff - zc * se, mean_diff + zc * se) if se > 0 else (mean_diff, mean_diff)
    return {
        "n": n,
        "mean_diff": mean_diff,
        "se_diff": se,
        "ci_low": ci[0],
        "ci_high": ci[1],
        "z": z,
        "p_value": p_value,
        "conf": conf,
        "verdict": "different" if p_value < (1.0 - conf) else "indistinguishable",
    }


def format_interval(low, high):
    """Human-readable ``[low; high]`` string."""
    return f"[{low:+.5f}; {high:+.5f}]"
