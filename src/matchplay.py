"""Match driver: plays a complete match with a real rally engine.

One player is ``A`` (the *server under study*): on its own serves the serve type
is chosen by a bandit strategy, and the strategy is rewarded with the point if
it wins it.  The other player is the AI opponent, which serves, returns and
rallies like a player and reads the server's habits according to its difficulty.

The driver is shared by the ``run_full_match.py`` CLI, the match video renderer
and the integration tests, so the rules, the rally engine and the research
bookkeeping are defined exactly once.

Research bridge
---------------
``A``'s serve choice is a bandit arm; the reward comes from a full rally, not
from a fixed matrix; and the opponent's anticipation makes the payoff
non-stationary.  The same driver therefore produces both a playable match and
the data the research part analyses.
"""
import json
import random
from dataclasses import asdict, dataclass, field

from . import config as C
from .ai import make_opponent
from .ledger import append_match
from .player import make_player
from .rally import RallyResult, simulate_rally
from .rules import get_rules
from .strategies import make_rng, make_strategy

DEFAULT_BEST_OF = {"table_tennis": 5, "tennis": 3}
MATCH_ENV_OFFSET = 17          # environment stream of the match (draws, not strategy)


@dataclass
class MatchOutcome:
    record: dict
    points: list = field(default_factory=list)
    events: list = field(default_factory=list)

    @property
    def winner(self):
        return self.record["winner"]

    def to_json(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"record": self.record, "points": self.points},
                      fh, ensure_ascii=False, indent=2)
        return path


def _stroke_dict(stroke):
    d = asdict(stroke)
    d["landing"] = [round(float(d["landing"][0]), 4), round(float(d["landing"][1]), 4)]
    d["speed"] = round(float(d["speed"]), 2)
    d["pressure"] = round(float(d["pressure"]), 3)
    return d


def play_match(strategy_name="thompson", difficulty="medium", rules_name="table_tennis",
               seed=C.SEED, best_of=None, save=True, ledger=None, verbose=False,
               our_level=0.66):
    """Play one complete match and return a :class:`MatchOutcome`."""
    rules = get_rules(rules_name)
    if best_of is not None:
        if rules_name == "table_tennis":
            rules.games_to_win = max(1, (best_of + 1) // 2)
        else:
            rules.sets_to_win = max(1, (best_of + 1) // 2)
    best_of = best_of or DEFAULT_BEST_OF[rules_name]

    state = rules.new_state(server="A")
    us = make_player("You", our_level, "balanced")
    opponent = make_opponent(difficulty, name="Opponent", seed=seed)
    strat = make_strategy(strategy_name, make_rng(seed, strategy_name))
    rng = random.Random(seed + MATCH_ENV_OFFSET)

    serve_counts = [0] * 6
    serve_wins = [0] * 6
    rally_lengths = []
    reasons = {}
    points = []
    events = []
    expected_hits = 0
    expected_attempts = 0
    volley_faults = 0

    while not rules.is_over(state):
        server_side = state.server
        if server_side == "A":
            arm = strat.select()
            expected = opponent.anticipate(rng)
            result = simulate_rally(us, opponent, "A", arm, rng, expected_arm=expected)
            won = result.winner == "A"
            strat.update(arm, 1 if won else 0)
            opponent.observe_server_arm(arm)
            serve_counts[arm] += 1
            if won:
                serve_wins[arm] += 1
            if expected is not None:
                expected_attempts += 1
                expected_hits += 1 if expected == arm else 0
                opponent.note_result(expected, arm)
        else:
            arm = opponent.choose_serve_arm(rng)
            expected = None
            result = simulate_rally(opponent, us, "B", arm, rng, expected_arm=expected)

        us.tick()
        opponent.tick()
        rally_lengths.append(result.length)
        reasons[result.reason] = reasons.get(result.reason, 0) + 1
        if result.violations:
            volley_faults += len(result.violations)

        point_events = rules.award_point(state, result.winner)
        events.extend(point_events)

        points.append({
            "n": len(points) + 1,
            "server": server_side,
            "serve_arm": int(arm),
            "serve_name": C.serve_name(arm),
            "expected_arm": None if expected is None else int(expected),
            "winner": result.winner,
            "reason": result.reason,
            "length": int(result.length),
            "violations": len(result.violations),
            "bounce_log": result.bounce_log(),
            "score": {"points": list(state.points), "games": list(state.games),
                      "sets": list(state.sets), "server": state.server,
                      "tiebreak": state.tiebreak},
            "strokes": [_stroke_dict(s) for s in result.strokes],
        })
        if verbose:
            print(f"  {len(points):>3}. подача {'нашей' if server_side == 'A' else 'соперника'}"
                  f" {C.serve_name(arm):<12} | розыгрыш {result.length:>2} ударов |"
                  f" очко {'нам' if result.winner == 'A' else 'сопернику'}"
                  f" ({result.reason}) | {rules.describe(state)}")

    won_by_us = state.winner == "A"
    stats = {
        "points_played": len(points),
        "mean_rally_length": sum(rally_lengths) / len(rally_lengths),
        "max_rally_length": max(rally_lengths),
        "reasons": reasons,
        "our_serve_points": sum(serve_counts),
        "our_serve_wins": sum(serve_wins),
        "our_serve_win_rate": (sum(serve_wins) / sum(serve_counts)) if sum(serve_counts) else 0.0,
        "serve_selection_share": [c / max(1, sum(serve_counts)) for c in serve_counts],
        "opponent_read_accuracy": (expected_hits / expected_attempts) if expected_attempts else 0.0,
        "volley_faults": volley_faults,
        "volley_fault_rate": volley_faults / max(1, len(points)),
    }
    record = {
        "rules": rules_name,
        "best_of": best_of,
        "strategy": strategy_name,
        "difficulty": difficulty,
        "seed": int(seed),
        "winner": state.winner,
        "we_won": won_by_us,
        "score": {
            "points": list(state.points),
            "games": list(state.games),
            "sets": list(state.sets),
            "text": (f"games {state.games[0]}:{state.games[1]}"
                     if rules_name == "table_tennis"
                     else f"sets {state.sets[0]}:{state.sets[1]}, "
                          f"games {state.games[0]}:{state.games[1]}"),
        },
        "stats": stats,
        "events_tail": events[-12:],
    }
    outcome = MatchOutcome(record=record, points=points, events=events)
    if save:
        append_match(record, ledger)
    return outcome


def final_banner(outcome):
    """Multi-line human summary of a finished match."""
    rec = outcome.record
    stats = rec["stats"]
    lines = [
        "",
        "=" * 66,
        f"МАТЧ ЗАВЕРШЁН: {'победа нашей стороны' if rec['we_won'] else 'победа соперника'}"
        f"  ({rec['winner']})",
        f"  правила        : {rec['rules']} (до {rec['best_of']})",
        f"  стратегия      : {rec['strategy']}   сложность: {rec['difficulty']}",
        f"  итог           : {rec['score']['text']}, очков разыграно {stats['points_played']}",
        f"  средняя длина  : {stats['mean_rally_length']:.2f} удара"
        f" (максимум {stats['max_rally_length']})",
        f"  на своей подаче: {stats['our_serve_win_rate']*100:.1f}% очков",
        f"  чтение соперника: {stats['opponent_read_accuracy']*100:.1f}% угаданных подач",
        "=" * 66,
    ]
    return "\n".join(lines)
