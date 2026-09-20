"""Opponent AI: difficulty levels and an adaptive serve reader.

The opponent is a full player (it serves, returns and rallies) whose behaviour
is governed by four difficulty presets.  Beyond raw skill, the harder presets
*read* the server: they keep a running count of which serve type the opponent
uses and commit their anticipation to the most likely one.  That single
mechanism is the bridge to the research part - against such an opponent the
reception matrix is no longer fixed, because the diagonal that rewards correct
anticipation follows the server's habits.
"""
import random

from .player import Player, Skills, make_player

DIFFICULTIES = {
    "easy": {
        "label": "Лёгкий",
        "level": 0.42,
        "style": "balanced",
        "adaptation": 0.0,
        "reaction_bonus": -0.10,
        "risk": 0.15,
    },
    "medium": {
        "label": "Средний",
        "level": 0.58,
        "style": "balanced",
        "adaptation": 0.25,
        "reaction_bonus": 0.0,
        "risk": 0.30,
    },
    "hard": {
        "label": "Сложный",
        "level": 0.72,
        "style": "attacker",
        "adaptation": 0.55,
        "reaction_bonus": 0.06,
        "risk": 0.45,
    },
    "pro": {
        "label": "Профи",
        "level": 0.86,
        "style": "attacker",
        "adaptation": 0.85,
        "reaction_bonus": 0.12,
        "risk": 0.60,
    },
}


class AdaptiveOpponent(Player):
    """A player that also models what the server is doing.

    ``anticipate`` returns the serve type the opponent expects; with the ``pro``
    preset it picks the server's favourite serve 85% of the time, with ``easy``
    it never reads at all.
    """

    def __init__(self, name, difficulty="medium", seed=42):
        cfg = DIFFICULTIES[difficulty]
        base = make_player(name, cfg["level"], cfg["style"])
        super().__init__(name=base.name, skills=base.skills, style=base.style,
                         early_bias=base.early_bias)
        self.difficulty = difficulty
        self.adaptation = cfg["adaptation"]
        self.risk = cfg["risk"]
        self.serve_memory = [0] * 6
        self.guesses = 0
        self.correct_guesses = 0
        self.rng = random.Random(seed + 555)

    # ------------------------------------------------------------- reading
    def observe_server_arm(self, arm):
        """Record which serve the opponent just used."""
        self.serve_memory[int(arm) % 6] += 1

    def anticipate(self, rng):
        """Return the serve type this opponent expects next (or None if blind)."""
        total = sum(self.serve_memory)
        if self.adaptation <= 0.0 or total < 3:
            return None
        if rng.random() < self.adaptation:
            expected = max(range(6), key=lambda a: (self.serve_memory[a], -a))
            self.guesses += 1
            return expected
        return None

    def note_result(self, expected, actual):
        if expected is not None and expected == actual:
            self.correct_guesses += 1

    def read_accuracy(self):
        return (self.correct_guesses / self.guesses) if self.guesses else 0.0

    # ------------------------------------------------------------- serving
    def choose_serve_arm(self, rng):
        """The opponent's own serve choice: slightly biased to its better serves."""
        # a light preference for the first three (spin) serves, otherwise uniform
        weights = [1.15, 1.10, 1.05, 0.95, 0.90, 0.85]
        total = sum(weights)
        r = rng.random() * total
        acc = 0.0
        for arm, w in enumerate(weights):
            acc += w
            if r <= acc:
                return arm
        return 5

    def difficulty_banner(self):
        cfg = DIFFICULTIES[self.difficulty]
        return (f"{cfg['label']} (адаптация {self.adaptation:.2f}, "
                f"риск {self.risk:.2f}, уровень {cfg['level']:.2f})")


def make_opponent(difficulty="medium", name="Opponent", seed=42):
    """Factory used by the CLIs, the ledger and the tests."""
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"unknown difficulty {difficulty!r}; "
                         f"expected one of {list(DIFFICULTIES)}")
    return AdaptiveOpponent(name=name, difficulty=difficulty, seed=seed)


def difficulty_table():
    """Human-readable preset table for the documentation and the CLI."""
    rows = []
    for key, cfg in DIFFICULTIES.items():
        rows.append((key, cfg["label"], cfg["level"], cfg["adaptation"], cfg["risk"]))
    return rows
