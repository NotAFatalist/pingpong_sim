"""Tests for the rule of the bounce: a player may strike the ball only after it
has bounced on their own half.

The rule is checked from both sides of the table and for both roles (server and
receiver), together with the rally log that records bounce side, contact
legality and the outcome.
"""
import random

import pytest

from src import config as C
from src.ai import make_opponent
from src.matchplay import play_match
from src.player import Player, Skills, make_player
from src.rally import (OWN_HALF, VOLOLEY_FAULT, simulate_rally, side_of,
                       stroke_trajectory)

SERVER = make_player("S", 0.7, "attacker")
RECEIVER = make_player("R", 0.62, "balanced")
# a player who never reaches for the ball early: only legal contacts
PATIENT = make_player("P", 0.7, "defender", early_bias=0.0)
# a player who always tries to volley: every contact violates the rule
EAGER = make_player("E", 0.7, "attacker", early_bias=1.0)
# a player who reaches early now and then: legal returns mostly, occasional volley
OFTEN = make_player("O", 0.7, "attacker", early_bias=0.35)


# ------------------------------------------------------------------ geometry
def test_halves_are_owned_by_opposite_players():
    assert OWN_HALF["A"] < 0 < OWN_HALF["B"]
    assert side_of(-0.5) == "A" and side_of(0.5) == "B"
    assert side_of(0.0) == "B"          # the net line belongs to B's half by convention


def test_every_stroke_lands_on_the_opponents_half():
    """The ball must cross the net: A's strokes land in x > 0, B's in x < 0."""
    rng = random.Random(1)
    checked = 0
    for _ in range(200):
        res = simulate_rally(PATIENT, make_player("R2", 0.6, "balanced", early_bias=0.0),
                             "A", 0, rng)
        for s in res.strokes:
            expected_sign = -OWN_HALF[s.player]
            if s.ok:
                assert s.landing[0] * expected_sign > 0, \
                    f"stroke {s.index} by {s.player} landed on its own half"
                checked += 1
    assert checked > 100


def test_bounces_alternate_between_halves():
    rng = random.Random(2)
    for _ in range(50):
        res = simulate_rally(PATIENT, make_player("R3", 0.6, "balanced", early_bias=0.0),
                             "A", 3, rng)
        sides = [b.side for b in res.bounces]
        if len(sides) >= 2:
            assert sides[0] != sides[1], "the first two bounces must be on different halves"
        assert all(b.kind in ("serve_own", "serve_receiver", "rally") for b in res.bounces)


# ---------------------------------------------------------------------- rule
def test_legal_contact_is_marked_in_the_log():
    rng = random.Random(3)
    res = simulate_rally(PATIENT, make_player("R4", 0.6, "balanced", early_bias=0.0),
                         "A", 0, rng)
    assert not res.violations
    for s in res.strokes:
        assert s.legal_contact is True
        if s.index == 1:
            # the serve is struck from the toss, not after a bounce on own half
            assert s.bounces_before == 0
        else:
            assert s.bounces_before >= 1


def test_volley_before_the_bounce_is_a_fault():
    """The receiver takes the serve out of the air: the stroke is void."""
    rng = random.Random(4)
    res = simulate_rally(PATIENT, EAGER, "A", 0, rng)

    assert res.reason == VOLOLEY_FAULT
    assert res.winner == "A"                      # the point goes to the opponent
    assert res.receiver_returned is False
    assert res.violations and res.violations[0]["rule"] == VOLOLEY_FAULT
    offender = res.strokes[-1]
    assert offender.player == "B" and offender.legal_contact is False
    assert offender.ok is False
    assert offender.bounces_before == 0            # no bounce on B's half beforehand


def test_volley_rule_is_symmetric_for_both_players():
    """Mirror scenario: B serves, A takes the serve out of the air - same verdict."""
    rng = random.Random(5)
    res = simulate_rally(PATIENT, EAGER, "B", 0, rng)
    assert res.reason == VOLOLEY_FAULT
    assert res.winner == "B"                       # the point goes to the opponent of the offender
    assert res.violations[0]["player"] == "A"
    assert res.strokes[-1].player == "A"
    assert res.strokes[-1].legal_contact is False
    assert res.strokes[-1].bounces_before == 0


def test_volley_fault_in_the_middle_of_a_rally():
    """A rally stroke taken out of the air also stops the rally."""
    rng = random.Random(6)
    faulted = 0
    for _ in range(200):
        res = simulate_rally(PATIENT, OFTEN, "A", 0, rng)
        if res.reason == VOLOLEY_FAULT and res.length > 3:
            faulted += 1
            assert res.violations[0]["stroke"] > 3
    assert faulted > 0


def test_bounce_log_shape():
    rng = random.Random(7)
    res = simulate_rally(PATIENT, make_player("R5", 0.6, "balanced", early_bias=0.0),
                         "A", 2, rng)
    log = res.bounce_log()
    assert set(log) >= {"winner", "reason", "strokes", "violations", "bounces", "contacts"}
    assert len(log["contacts"]) == res.length
    assert all(c["contact_legal"] for c in log["contacts"])
    assert log["bounces"], "a finished rally must have recorded at least one bounce"
    assert all("side" in b and "x" in b for b in log["bounces"])


def test_illegal_contact_is_absent_from_legal_rallies():
    """Regression guard: with patient players no violation may appear."""
    rng = random.Random(8)
    for _ in range(200):
        res = simulate_rally(PATIENT, PATIENT, "A", 0, rng)
        assert res.violations == []
        assert res.reason != VOLOLEY_FAULT


# ---------------------------------------------------------------------- match
def test_match_records_violations_and_stays_consistent():
    outcome = play_match("thompson", "hard", "table_tennis", seed=42,
                         best_of=3, save=False)
    stats = outcome.record["stats"]
    assert "volley_faults" in stats and "volley_fault_rate" in stats
    assert 0.0 <= stats["volley_fault_rate"] <= 1.0
    points = outcome.points
    assert len(points) == stats["points_played"]
    counted = 0
    for p in points:
        log = p["bounce_log"]
        assert log["winner"] in ("A", "B")
        assert len(log["contacts"]) == p["length"]
        if p["reason"] == "double_fault":
            assert log["bounces"] == []          # a faulted serve never touched the table
        else:
            assert len(log["bounces"]) >= 1
            kinds = [b["kind"] for b in log["bounces"]]
            if "serve_receiver" in kinds:
                assert "serve_own" in kinds       # a counted serve bounced twice
        if p["violations"]:
            counted += p["violations"]
            assert log["violations"], "a violation must be visible in the log"
    assert counted == stats["volley_faults"]
    # the score after the last point matches the recorded result: best of three
    # means the winner took two games
    last = points[-1]["score"]
    assert max(last["games"]) >= 2
    assert max(outcome.record["score"]["games"]) >= 2


def test_no_violation_when_nobody_reaches_early():
    """With volley-free players the match must contain zero rule violations."""
    import src.matchplay as mp_module
    import src.ai as ai_module

    real_player, real_opponent = mp_module.make_player, mp_module.make_opponent

    def patient_player(name, level=0.66, style="balanced", **kw):
        return real_player(name, level, style, early_bias=0.0)

    def patient_opponent(difficulty="medium", name="Opponent", seed=42):
        opp = real_opponent(difficulty, name, seed)
        opp.early_bias = 0.0
        return opp

    mp_module.make_player = patient_player
    mp_module.make_opponent = patient_opponent
    try:
        outcome = play_match("ucb1", "easy", "table_tennis", seed=7,
                             best_of=3, save=False)
    finally:
        mp_module.make_player, mp_module.make_opponent = real_player, real_opponent
    assert outcome.record["stats"]["volley_faults"] == 0
    assert all(p["violations"] == 0 for p in outcome.points)


def test_trajectory_helper_still_available():
    x, y, h = stroke_trajectory((0.9, 0.0), 10.0, "top", start=(-1.2, 0.0))
    assert x[0] < 0 < x[-1]          # the path crosses the net
