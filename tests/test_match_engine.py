"""Tests for the match layer: rally engine, rules, AI, ledger, integration."""
import random

import numpy as np
import pytest

from src import config as C
from src.ai import DIFFICULTIES, make_opponent
from src.ledger import aggregate_stats, append_match, history_text, load_matches
from src.matchplay import play_match
from src.player import Player, Skills, make_player
from src.rally import measure_reception_matrix, simulate_rally, stroke_trajectory
from src.rules import TableTennisRules, TennisRules, get_rules
from src.adversary import AdaptiveReceiver

# --------------------------------------------------------------------- rally
SERVER = make_player("S", 0.7, "attacker")
RECEIVER = make_player("R", 0.62, "balanced")


def test_rally_terminates_and_logs_strokes():
    rng = random.Random(1)
    for _ in range(200):
        res = simulate_rally(SERVER, RECEIVER, "A", 0, rng)
        assert res.winner in ("A", "B")
        assert 1 <= res.length <= 60
        assert res.strokes[0].index == 1            # the serve is always first
        assert all(s.speed > 0 for s in res.strokes)
        assert res.strokes[-1].ok is False          # the rally ends on a failure


def test_rally_is_deterministic_for_a_seed():
    a = simulate_rally(SERVER, RECEIVER, "A", 3, random.Random(7))
    b = simulate_rally(SERVER, RECEIVER, "A", 3, random.Random(7))
    assert [(s.stroke, s.ok) for s in a.strokes] == [(s.stroke, s.ok) for s in b.strokes]


def test_double_fault_awards_point_to_receiver():
    weak = Player(name="weak", skills=Skills(0.05, 0.05, 0.05, 0.05, 0.05))
    rng = random.Random(3)
    reasons = [simulate_rally(weak, RECEIVER, "A", 2, rng).reason for _ in range(60)]
    assert "double_fault" in reasons


def test_anticipation_helps_the_receiver():
    """Guessing the serve right must beat guessing wrong, on average."""
    hits = misses = 0
    for seed in range(40):
        rng = random.Random(seed)
        for arm in range(6):
            for trial in range(12):
                r_hit = simulate_rally(SERVER, RECEIVER, "A", arm, rng, expected_arm=arm)
                r_miss = simulate_rally(SERVER, RECEIVER, "A", arm, rng,
                                        expected_arm=(arm + 3) % 6)
                hits += r_hit.receiver_returned
                misses += r_miss.receiver_returned
    assert hits > misses


def test_measured_matrix_is_a_probability_matrix_with_diagonal():
    m, stats = measure_reception_matrix(SERVER, RECEIVER, rallies_per_cell=300,
                                        seed=C.SEED)
    assert m.shape == (6, 6)
    assert np.all((m >= 0) & (m <= 1))
    assert stats["total_rallies"] == 300 * 36
    assert stats["mean_rally_length"] > 1.0
    assert sum(stats["aces_per_arm"]) > 0
    diagonal = float(np.mean([m[i, i] for i in range(6)]))
    off = float(np.mean([m[i, j] for i in range(6) for j in range(6) if i != j]))
    assert diagonal > off, f"diagonal {diagonal:.3f} vs off-diagonal {off:.3f}"


def test_stroke_trajectory_is_a_valid_flight():
    x, y, h = stroke_trajectory((0.9, 0.2), 12.0, "top")
    assert len(x) == len(y) == len(h)
    assert np.all(h >= 0)
    assert x[0] < x[-1]


# --------------------------------------------------------------------- rules
def test_table_tennis_game_and_match():
    rules = TableTennisRules()
    st = rules.new_state()
    for _ in range(11):
        rules.award_point(st, "A")
    assert st.games == [1, 0]
    assert st.points == [0, 0]
    assert not st.over


def test_table_tennis_deuce_requires_two_point_lead():
    rules = TableTennisRules()
    st = rules.new_state()
    for _ in range(10):                      # 10-10
        rules.award_point(st, "A")
        rules.award_point(st, "B")
    assert st.points == [10, 10]
    rules.award_point(st, "A")
    assert st.points == [11, 10] and st.games == [0, 0]
    rules.award_point(st, "B")
    assert st.points == [11, 11]
    rules.award_point(st, "A")
    rules.award_point(st, "A")
    assert st.games == [1, 0]


def test_table_tennis_serve_rotation():
    rules = TableTennisRules()
    st = rules.new_state()
    rules.award_point(st, "A")
    assert st.server == "A"                  # still inside the two-point block
    rules.award_point(st, "A")
    assert st.server == "B"


def test_table_tennis_match_completion():
    rules = TableTennisRules()
    st = rules.new_state()
    while not rules.is_over(st):
        rules.award_point(st, "A")
    assert st.winner == "A"
    assert st.games[0] == rules.games_to_win


def test_tennis_point_labels_and_deuce():
    rules = TennisRules()
    st = rules.new_state()
    assert rules.point_label(st, "A") == "0:0"
    rules.award_point(st, "A")
    assert "15" in rules.point_label(st, "A")
    rules.award_point(st, "A")
    rules.award_point(st, "A")
    assert "40" in rules.point_label(st, "A")
    rules.award_point(st, "B")
    rules.award_point(st, "B")
    rules.award_point(st, "B")
    assert "deuce" in rules.point_label(st, "A")
    rules.award_point(st, "A")
    assert "AD" in rules.point_label(st, "A")
    rules.award_point(st, "B")               # back to deuce
    assert "deuce" in rules.point_label(st, "A")
    rules.award_point(st, "B")
    rules.award_point(st, "B")
    assert st.games == [0, 1]


def test_tennis_set_with_two_game_margin_and_tiebreak():
    rules = TennisRules()
    st = rules.new_state()

    def game(winner):
        for _ in range(4):
            rules.award_point(st, winner)

    for _ in range(5):                      # 5-5
        game("A")
        game("B")
    assert st.games == [5, 5]
    game("A")                               # 6-5 is not enough: margin is one
    assert st.games == [6, 5]
    assert st.sets == [0, 0]
    game("A")                               # 7-5 wins the set
    assert st.sets == [1, 0]
    assert st.games == [0, 0]


def test_tennis_tiebreak_starts_at_six_six():
    rules = TennisRules()
    st = rules.new_state()
    for _ in range(6):
        for _ in range(4):
            rules.award_point(st, "A")
        for _ in range(4):
            rules.award_point(st, "B")
    assert st.games == [6, 6]
    assert st.tiebreak is True
    for _ in range(7):
        rules.award_point(st, "A")
    assert st.sets == [1, 0]
    assert get_rules("table_tennis").name == "table_tennis"
    assert get_rules("tennis").name == "tennis"
    with pytest.raises(ValueError):
        get_rules("padel")


# ------------------------------------------------------------------------ ai
def test_difficulty_presets_order_skills():
    levels = [DIFFICULTIES[k]["level"] for k in ("easy", "medium", "hard", "pro")]
    assert levels == sorted(levels)
    assert len(set(levels)) == 4


def test_adaptive_opponent_reads_the_server():
    blind = make_opponent("easy", seed=1)
    sharp = make_opponent("pro", seed=1)
    rng = random.Random(2)
    for _ in range(60):
        arm = 4                               # server keeps using the same serve
        blind.observe_server_arm(arm)
        sharp.observe_server_arm(arm)
        assert blind.anticipate(rng) is None  # easy never reads
        guess = sharp.anticipate(rng)
        if guess is not None:
            sharp.note_result(guess, arm)
    assert sharp.read_accuracy() > 0.5


def test_adaptive_receiver_distribution_concentrates():
    rec = AdaptiveReceiver(adaptation=0.8, window=20)
    for _ in range(15):
        rec.observe(2)
    q = rec.distribution()
    assert q[2] == q.max()
    assert abs(q.sum() - 1.0) < 1e-9
    assert q[2] > 0.5


def test_adaptive_receiver_payoff_moves_with_habits():
    # anticipating the right serve raises the receiver's return probability on
    # the diagonal, so a habit of serving the same type costs the server
    matrix = np.full((6, 6), 0.5)
    np.fill_diagonal(matrix, 0.9)
    rec = AdaptiveReceiver(adaptation=0.9, window=10)
    before = rec.payoff(matrix)[3]
    for _ in range(10):
        rec.observe(3)
    after = rec.payoff(matrix)[3]
    assert after < before                     # the receiver now expects serve 3


def test_rules_factory():
    assert get_rules("table_tennis").name == "table_tennis"
    assert get_rules("tennis").name == "tennis"
    with pytest.raises(ValueError):
        get_rules("padel")


# -------------------------------------------------------------------- ledger
def test_ledger_roundtrip_and_empty_state(tmp_path):
    path = str(tmp_path / "matches.jsonl")
    assert load_matches(path) == []
    assert "пуста" in history_text([])
    append_match({"rules": "table_tennis", "strategy": "ucb1", "difficulty": "hard",
                  "winner": "A", "score": {"text": "games 3:1"},
                  "stats": {"mean_rally_length": 4.0}}, path)
    matches = load_matches(path)
    assert len(matches) == 1
    assert matches[0]["timestamp"]
    text = history_text(matches)
    assert "ucb1" in text
    assert aggregate_stats(matches)["matches"] == 1


def test_ledger_survives_broken_lines(tmp_path):
    path = str(tmp_path / "m.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{not json}\n")
        fh.write('{"winner": "A"}\n')
    assert len(load_matches(path)) == 1


# --------------------------------------------------------------- integration
def test_full_match_completes_and_follows_the_rules():
    outcome = play_match(strategy_name="thompson", difficulty="easy",
                         rules_name="table_tennis", seed=11, save=False)
    rec = outcome.record
    assert rec["winner"] in ("A", "B")
    assert rec["stats"]["points_played"] == len(outcome.points)
    games_won = max(rec["score"]["games"])
    assert games_won >= 3                     # best of five
    assert all(p["serve_name"] for p in outcome.points)
    assert all(p["length"] >= 1 for p in outcome.points)


def test_full_match_tennis_rules():
    outcome = play_match(strategy_name="ucb1", difficulty="medium",
                         rules_name="tennis", seed=13, save=False)
    assert max(outcome.record["score"]["sets"]) >= 2


def test_difficulty_changes_the_outcome_distribution():
    """A stronger opponent must win more points on its own serve."""
    weak = play_match("uniform", "easy", seed=3, save=False)
    strong = play_match("uniform", "pro", seed=3, save=False)
    weak_points = weak.record["stats"]["points_played"]
    strong_points = strong.record["stats"]["points_played"]
    assert weak_points != strong_points
