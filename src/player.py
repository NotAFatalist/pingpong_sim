"""Player model: skills, strokes, fatigue and the decisions a player makes.

A player is not a coin: it has a *skill profile* that determines how reliably
it performs each stroke under pressure, and it chooses strokes by expected
value.  The rally engine (:mod:`src.rally`) uses this to decide whether a serve
lands, whether a return comes back, and how a rally ends.

Skill dimensions (all in [0, 1])
--------------------------------
reaction      how early the player reads the opponent's stroke
precision     how close to the intended target the ball lands
power         how much speed the player generates
consistency   how rarely the player makes unforced errors
stamina       how slowly fatigue degrades the other four
"""
from dataclasses import dataclass, field, replace

# Stroke catalogue.  ``difficulty`` is the inherent risk of the stroke,
# ``power`` its typical speed (m/s), ``spin`` its spin class.
STROKES = {
    "serve_flat": {"difficulty": 0.18, "power": 12.0, "spin": "none", "aggressive": False},
    "serve_backspin": {"difficulty": 0.22, "power": 8.0, "spin": "back", "aggressive": False},
    "serve_topspin": {"difficulty": 0.28, "power": 10.0, "spin": "top", "aggressive": True},
    "serve_sidespin": {"difficulty": 0.26, "power": 9.0, "spin": "side", "aggressive": True},
    "return_block": {"difficulty": 0.16, "power": 9.0, "spin": "none", "aggressive": False},
    "return_push": {"difficulty": 0.20, "power": 7.0, "spin": "back", "aggressive": False},
    "return_flip": {"difficulty": 0.34, "power": 11.0, "spin": "top", "aggressive": True},
    "fh_topspin": {"difficulty": 0.30, "power": 16.0, "spin": "top", "aggressive": True},
    "bh_topspin": {"difficulty": 0.34, "power": 14.0, "spin": "top", "aggressive": True},
    "fh_drive": {"difficulty": 0.26, "power": 17.0, "spin": "none", "aggressive": True},
    "bh_drive": {"difficulty": 0.30, "power": 15.0, "spin": "none", "aggressive": True},
    "block": {"difficulty": 0.14, "power": 10.0, "spin": "none", "aggressive": False},
    "chop": {"difficulty": 0.36, "power": 6.0, "spin": "back", "aggressive": False},
    "lob": {"difficulty": 0.24, "power": 5.0, "spin": "back", "aggressive": False},
}

# Which serve arm of the bandit taxonomy maps to which stroke entry.
SERVE_STROKE = {
    0: "serve_topspin",      # Topspin
    1: "serve_backspin",     # Backspin
    2: "serve_sidespin",     # Side-spin
    3: "serve_backspin",     # Short push
    4: "serve_flat",         # Long fast
    5: "serve_flat",         # No-spin
}


@dataclass
class Skills:
    reaction: float = 0.6
    precision: float = 0.6
    power: float = 0.6
    consistency: float = 0.6
    stamina: float = 0.6

    def scaled(self, factor):
        """Return a copy with every skill multiplied by ``factor`` (capped)."""
        return Skills(*[min(1.0, max(0.05, v * factor)) for v in
                        (self.reaction, self.precision, self.power,
                         self.consistency, self.stamina)])


@dataclass
class Player:
    name: str
    skills: Skills = field(default_factory=Skills)
    style: str = "balanced"          # balanced | attacker | defender
    points_played: int = 0
    early_bias: float = 0.06         # how often the player tries a volley (>= 1.0 means always)

    def wants_early_contact(self, rng):
        """Does the player try to take the ball out of the air?

        Table tennis forbids volleying, so this is a *choice with a cost*:
        aggressive, powerful players reach for the ball earlier and therefore
        commit more volley faults.  The rally engine rejects such a contact and
        awards the point to the opponent.
        """
        bias = self.early_bias
        if bias >= 1.0:
            # an explicit "always" setting: used by the rule tests and by the
            # interactive demonstration of the volley fault
            return True
        if self.style == "attacker":
            bias *= 1.6
        elif self.style == "defender":
            bias *= 0.4
        bias *= 0.6 + self.effective("power")
        return rng.random() < min(0.25, bias)

    # ------------------------------------------------------------------ state
    @property
    def fatigue(self):
        """0.0 fresh ... approaching 1.0 at the end of a long match."""
        return min(0.85, self.points_played / 220.0 * (1.0 - self.skills.stamina * 0.6))

    def effective(self, skill_name):
        """Skill after fatigue (stamina slows the decay)."""
        base = getattr(self.skills, skill_name)
        return max(0.05, base * (1.0 - self.fatigue * 0.5))

    def tick(self, points=1):
        self.points_played += points

    # ---------------------------------------------------------------- strokes
    def success_probability(self, stroke, pressure=0.0):
        """Probability that this stroke lands legally.

        ``pressure`` is the opponent-induced difficulty in [0, 1] - a fast,
        heavily spun ball arriving deep is harder to handle than a slow one.
        """
        spec = STROKES[stroke]
        skill = (self.effective("precision") * 0.5
                 + self.effective("consistency") * 0.5)
        if spec["aggressive"]:
            skill = skill * 0.75 + self.effective("power") * 0.25
        p = 1.0 - spec["difficulty"] * (1.7 - skill * 1.4) - pressure * 0.35
        return float(min(0.985, max(0.05, p)))

    def read_quality(self, spin, speed):
        """How well the player reads an incoming ball (feeds the pressure term)."""
        spin_penalty = {"none": 0.0, "top": 0.12, "back": 0.08, "side": 0.16}[spin]
        speed_penalty = min(0.25, speed / 22.0)
        return float(min(1.0, self.effective("reaction") * (1.0 - spin_penalty - speed_penalty)))

    def choose_stroke(self, situation, rng):
        """Pick a stroke by expected value.

        ``situation`` carries ``phase`` ('serve' | 'return' | 'rally'),
        ``incoming`` (dict with spin/speed) and ``aggressive_bias``.
        """
        phase = situation.get("phase", "rally")
        incoming = situation.get("incoming", {"spin": "none", "speed": 8.0})
        read = self.read_quality(incoming["spin"], incoming["speed"])
        pressure = 1.0 - read
        bias = situation.get("aggressive_bias", 0.0)

        if phase == "serve":
            candidates = [s for s in STROKES if s.startswith("serve_")]
        elif phase == "return":
            candidates = [s for s in STROKES if s.startswith("return_")]
        else:
            candidates = ["fh_topspin", "bh_topspin", "fh_drive", "bh_drive",
                          "block", "chop", "lob"]

        best, best_value = None, -1e9
        for stroke in candidates:
            spec = STROKES[stroke]
            p_ok = self.success_probability(stroke, pressure)
            gain = spec["power"] / 17.0 + (0.35 if spec["aggressive"] else 0.0)
            value = p_ok * gain + bias * (0.4 if spec["aggressive"] else 0.0)
            value += rng.uniform(-0.06, 0.06)      # human noise in the choice
            if value > best_value:
                best, best_value = stroke, value
        return best


def make_player(name, level=0.6, style="balanced", early_bias=None):
    """Convenience constructor used by the CLIs, the AI and the tests."""
    s = Skills(level, level, level, level, level)
    if style == "attacker":
        s = replace(s, power=min(1.0, level * 1.15), consistency=level * 0.92)
    elif style == "defender":
        s = replace(s, consistency=min(1.0, level * 1.15), power=level * 0.9)
    if early_bias is None:
        # reaching for the ball before the bounce is a rare mistake, not the norm
        early_bias = 0.01 + 0.02 * level
    return Player(name=name, skills=s, style=style, early_bias=early_bias)
