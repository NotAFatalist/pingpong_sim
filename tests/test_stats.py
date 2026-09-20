"""Unit tests for the statistics helpers."""
import math

import pytest

from src.stats import wilson_interval, compare_proportions, paired_from_table


def test_wilson_known_value():
    # 500 successes out of 1000: the Wilson 95% interval is ~[0.469; 0.531]
    lo, hi = wilson_interval(500, 1000)
    assert abs(lo - 0.4685) < 0.002
    assert abs(hi - 0.5315) < 0.002


def test_wilson_contains_point_estimate():
    lo, hi = wilson_interval(528611, 1_000_000)
    assert lo < 0.528611 < hi


def test_wilson_extremes():
    lo, hi = wilson_interval(0, 10)
    assert lo < 1e-12              # boundary is clipped at 0
    assert 0.2 < hi < 0.35
    lo, hi = wilson_interval(10, 10)
    assert hi > 1.0 - 1e-12        # boundary is clipped at 1
    assert 0.65 < lo < 0.8


def test_compare_indistinguishable():
    cmp = compare_proportions(528_611, 1_000_000, 528_287, 1_000_000)
    assert cmp["verdict"] == "indistinguishable"
    assert abs(cmp["z"]) < 1.0


def test_compare_different():
    cmp = compare_proportions(600_000, 1_000_000, 500_000, 1_000_000)
    assert cmp["verdict"] == "different"
    assert cmp["p_value"] < 1e-6


def test_paired_from_table_indistinguishable():
    cmp = paired_from_table(n11=400, n10=50, n01=50, n00=500)
    assert cmp["verdict"] == "indistinguishable"
    assert abs(cmp["mean_diff"]) < 1e-9


def test_paired_from_table_different():
    cmp = paired_from_table(n11=400, n10=80, n01=20, n00=500)
    assert cmp["verdict"] == "different"
    assert cmp["mean_diff"] > 0


def test_paired_no_discordant_pairs():
    cmp = paired_from_table(n11=10, n10=0, n01=0, n00=10)
    assert cmp["verdict"] == "indistinguishable"
    assert cmp["se_diff"] == 0.0
