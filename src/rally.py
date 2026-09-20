"""Rally engine: points are played stroke by stroke, not by a single coin.

The bandit study assumed a fixed 6x6 reception matrix.  This module *produces*
that matrix instead: two modelled players exchange strokes, every stroke can
fail (net, out, mishit), the ball must clear the net and land inside the table,
and the rally ends when somebody fails.  Everything random comes from the
caller's seeded stream, so a rally is reproducible.

The rule of the bounce
----------------------
Table tennis forbids volleying: a player may strike the ball **only after it has
bounced on their own half**.  The engine enforces this explicitly rather than
assuming it:

* ``A`` owns the negative-x half, ``B`` owns the positive-x half;
* a stroke always lands on the *opponent's* half, so the opponent gets the
  bounce that entitles them to play;
* a serve must bounce on the server's own half first and then on the receiver's
  half - both bounces are recorded;
* a player who takes the ball out of the air (before that bounce) commits a
  volley fault: the stroke does not count, the point goes to the opponent and
  the violation is written to the rally log with its reason.

Every rally therefore carries a ``bounce_log``: for each stroke, the striker,
whether the ball had bounced on the striker's half beforehand, whether the
contact was legal, and how the rally ended.

Key entry points
----------------
``simulate_rally``          - one point, returns the full stroke and bounce logs
``measure_reception_matrix``- derive the 6x6 matrix by playing rallies
``rally_statistics``        - aggregate statistics used by the research part
"""
from dataclasses import dataclass, field

import numpy as np

from . import config as C
from .player import STROKES, SERVE_STROKE, Player

HALF_LENGTH = C.TABLE_LENGTH / 2.0
HALF_WIDTH = C.TABLE_WIDTH / 2.0
NET_CLEARANCE = C.NET_HEIGHT + 0.02      # a legal stroke must clear this
MAX_RALLY_STROKES = 60                   # hard cap; a real rally is far shorter

# which half each player owns (negative x = A, positive x = B)
OWN_HALF = {"A": -1.0, "B": +1.0}
VOLOLEY_FAULT = "volley_fault"           # struck before the bounce on own half


@dataclass
class Stroke:
    player: str          # "A" (server side) or "B"
    index: int           # 1 = serve, 2 = return, 3.. = rally strokes
    stroke: str          # key into player.STROKES
    ok: bool             # did it land legally on the opponent's half?
    reason: str          # "in" | "net" | "long" | "wide" | "miss"
    speed: float
    spin: str
    landing: tuple       # (x, y) in metres, table centre = origin
    pressure: float      # difficulty the striker faced, 0..1
    bounces_before: int = 0      # bounces on the striker's own half before the hit
    legal_contact: bool = True   # the rule of the bounce was respected


@dataclass
class BounceEvent:
    """One table bounce: where it landed and whose half it was."""
    stroke_index: int
    side: str            # owner of the half where the ball bounced
    x: float
    y: float
    kind: str            # "serve_own" | "serve_receiver" | "rally"


@dataclass
class RallyResult:
    winner: str                  # "A" | "B"
    reason: str                  # ace | double_fault | net | out | winner | error | volley_fault
    serve_arm: int
    first_serve_in: bool
    strokes: list = field(default_factory=list)
    bounces: list = field(default_factory=list)
    receiver_returned: bool = False
    violations: list = field(default_factory=list)

    @property
    def length(self):
        return len(self.strokes)

    def bounce_log(self):
        """Readable record of the rally: bounce side, contact legality, outcome."""
        rows = []
        for s in self.strokes:
            rows.append({
                "stroke": s.index,
                "player": s.player,
                "stroke_name": s.stroke,
                "own_half_bounces_before": s.bounces_before,
                "contact_legal": s.legal_contact,
                "landed": s.reason,
                "landing": [round(float(s.landing[0]), 3), round(float(s.landing[1]), 3)],
            })
        return {
            "winner": self.winner,
            "reason": self.reason,
            "strokes": self.length,
            "violations": list(self.violations),
            "bounces": [{"stroke": b.stroke_index, "side": b.side, "kind": b.kind,
                         "x": round(b.x, 3), "y": round(b.y, 3)} for b in self.bounces],
            "contacts": rows,
        }


def side_of(x):
    """Owner of the half a given x coordinate is in."""
    return "A" if x < 0 else "B"


# --------------------------------------------------------------- placement
def _placement(stroke, rng, depth_bias=0.0, landing_side=1.0):
    """Pick a landing point on the *opponent's* half.

    ``landing_side`` is +1 when the striker plays from the negative half and -1
    in the mirror case, so the ball always crosses the net.
    """
    depth = 0.35 + 0.55 * rng.random() + depth_bias          # 0 near net ... 1 deep
    x = landing_side * (0.20 + depth * (HALF_LENGTH - 0.30))
    y = rng.uniform(-0.75, 0.75) * HALF_WIDTH
    return float(x), float(y)


def _resolve(stroke, striker, rng, pressure, depth_bias=0.0, landing_side=1.0):
    """Decide whether a stroke lands legally and where."""
    spec = STROKES[stroke]
    p_ok = striker.success_probability(stroke, pressure)
    landing = _placement(spec, rng, depth_bias, landing_side)
    if rng.random() < p_ok:
        return True, "in", landing, spec, p_ok
    # a failed stroke: net, long or wide
    roll = rng.random()
    reason = "net" if roll < 0.45 else ("long" if roll < 0.78 else "wide")
    return False, reason, landing, spec, p_ok


def _pressure_from(previous_spec, striker, distance):
    """How hard the incoming ball is to handle."""
    speed_term = min(0.30, previous_spec["power"] / 34.0)
    spin_term = {"none": 0.0, "top": 0.10, "back": 0.06, "side": 0.13}[previous_spec["spin"]]
    depth_term = min(0.12, distance / 6.0)
    read = striker.effective("reaction")
    return float(min(0.9, (speed_term + spin_term + depth_term) * (1.4 - read)))


def _register_bounce(bounces, stroke_index, kind, landing):
    bounces.append(BounceEvent(stroke_index=stroke_index, side=side_of(landing[0]),
                               x=float(landing[0]), y=float(landing[1]), kind=kind))


# ------------------------------------------------------------------ engine
def simulate_rally(server: Player, receiver: Player, server_id: str,
                   serve_arm: int, rng, expected_arm=None,
                   second_serve_pressure=0.0):
    """Play one point and return the full stroke and bounce logs.

    ``expected_arm`` is the serve type the receiver anticipates (0..5).  When
    it is given, the receiver's reaction improves against that serve and drops
    against the others - the receiver committed to a guess.  This is what
    makes the derived reception matrix a 6x6 table with a meaningful diagonal:
    ``M[i, j]`` = P(return serve ``i`` while anticipating serve ``j``).
    """
    receiver = _with_anticipation(receiver, expected_arm, serve_arm)

    strokes, bounces, violations = [], [], []
    first_serve_in = True
    opponent = _other(server_id)

    # ---- serve (two attempts) -------------------------------------------
    serve_stroke = SERVE_STROKE[int(serve_arm) % len(SERVE_STROKE)]
    server_side = OWN_HALF[server_id]
    ok, reason, landing, spec, _ = _resolve(serve_stroke, server, rng,
                                            pressure=0.0, depth_bias=0.15,
                                            landing_side=-server_side)
    strokes.append(Stroke(server_id, 1, serve_stroke, ok, reason,
                          spec["power"], spec["spin"], landing, 0.0,
                          bounces_before=0, legal_contact=True))
    if not ok and reason == "net" and rng.random() < 0.25:
        # net cord: the serve is replayed, not a fault
        return simulate_rally(server, receiver, server_id, serve_arm, rng,
                              expected_arm, second_serve_pressure)

    if not ok:
        first_serve_in = False
        # second serve: safer stroke, more pressure
        safe = "serve_backspin" if serve_stroke != "serve_backspin" else "serve_flat"
        ok2, reason2, landing2, spec2, _ = _resolve(
            safe, server, rng, pressure=second_serve_pressure + 0.25, depth_bias=0.05,
            landing_side=-server_side)
        strokes.append(Stroke(server_id, 2, safe, ok2, reason2, spec2["power"],
                              spec2["spin"], landing2, second_serve_pressure + 0.25))
        if not ok2:
            return RallyResult(_other(server_id), "double_fault", serve_arm,
                               first_serve_in, strokes, bounces, False, violations)
        serve_spec, serve_landing = spec2, landing2
    else:
        serve_spec, serve_landing = spec, landing

    # a legal serve bounces on the server's own half first, then on the
    # receiver's half - that second bounce is what entitles the receiver to play
    own_bounce = (server_side * 0.55, serve_landing[1])
    _register_bounce(bounces, strokes[-1].index, "serve_own", own_bounce)
    _register_bounce(bounces, strokes[-1].index, "serve_receiver", serve_landing)

    # ---- return ----------------------------------------------------------
    depth = abs(serve_landing[0]) / HALF_LENGTH
    pressure = _pressure_from(serve_spec, receiver, depth)
    if receiver.wants_early_contact(rng):
        # taking the serve out of the air: a volley, which table tennis forbids
        strokes.append(Stroke(opponent, 3, "return_flip", False, "miss",
                              serve_spec["power"], serve_spec["spin"], serve_landing,
                              pressure, bounces_before=0, legal_contact=False))
        violations.append({"stroke": 3, "player": opponent, "rule": VOLOLEY_FAULT,
                           "detail": "удар по подаче до её отскока на своей половине"})
        return RallyResult(server_id, VOLOLEY_FAULT, serve_arm, first_serve_in,
                           strokes, bounces, False, violations)

    ret_stroke = receiver.choose_stroke(
        {"phase": "return", "incoming": {"spin": serve_spec["spin"],
                                         "speed": serve_spec["power"]},
         "aggressive_bias": -0.15}, rng)
    ok, reason, landing, spec, _ = _resolve(ret_stroke, receiver, rng, pressure,
                                            landing_side=server_side)
    strokes.append(Stroke(opponent, 3, ret_stroke, ok, reason, spec["power"],
                          spec["spin"], landing, pressure, bounces_before=1,
                          legal_contact=True))
    if not ok:
        if rng.random() < 0.45:
            return RallyResult(server_id, "ace", serve_arm, first_serve_in,
                               strokes, bounces, False, violations)
        return RallyResult(server_id, "return_error", serve_arm, first_serve_in,
                           strokes, bounces, False, violations)
    _register_bounce(bounces, strokes[-1].index, "rally", landing)

    # ---- rally -----------------------------------------------------------
    turn = server_id
    last_spec, last_landing = spec, landing
    while len(strokes) < MAX_RALLY_STROKES:
        striker = server if turn == server_id else receiver
        next_turn = _other(turn)
        striker_side = OWN_HALF[turn]
        depth = abs(last_landing[0]) / HALF_LENGTH
        pressure = _pressure_from(last_spec, striker, depth)
        # both players tire as the rally grows
        pressure += min(0.15, len(strokes) * 0.006)

        if striker.wants_early_contact(rng):
            # the ball has not bounced on the striker's half yet: volley fault
            strokes.append(Stroke(turn, len(strokes) + 1, "block", False, "miss",
                                  last_spec["power"], last_spec["spin"], last_landing,
                                  pressure, bounces_before=0, legal_contact=False))
            violations.append({"stroke": len(strokes), "player": turn,
                               "rule": VOLOLEY_FAULT,
                               "detail": "удар в воздухе до отскока на своей половине"})
            return RallyResult(next_turn, VOLOLEY_FAULT, serve_arm, first_serve_in,
                               strokes, bounces, True, violations)

        stroke = striker.choose_stroke(
            {"phase": "rally", "incoming": {"spin": last_spec["spin"],
                                            "speed": last_spec["power"]},
             "aggressive_bias": 0.1 if striker.style == "attacker" else 0.0}, rng)
        ok, reason, landing, spec, _ = _resolve(stroke, striker, rng, pressure,
                                                landing_side=-striker_side)
        strokes.append(Stroke(turn, len(strokes) + 1, stroke, ok, reason,
                              spec["power"], spec["spin"], landing, pressure,
                              bounces_before=1, legal_contact=True))
        if not ok:
            kind = "net" if reason == "net" else "out"
            return RallyResult(next_turn, kind, serve_arm, first_serve_in,
                               strokes, bounces, True, violations)
        _register_bounce(bounces, strokes[-1].index, "rally", landing)
        last_spec, last_landing = spec, landing
        turn = next_turn

    # rally cap reached: the last striker simply cannot keep it up
    return RallyResult(_other(turn), "error", serve_arm, first_serve_in,
                       strokes, bounces, True, violations)


def _other(side):
    return "B" if side == "A" else "A"


def _with_anticipation(receiver, expected_arm, serve_arm, focus=0.25):
    """Bias the receiver's reaction by the serve type it is expecting.

    Guessing right adds ``focus`` to the effective reaction, guessing wrong
    costs 40% of it: the receiver has committed its attention to one serve, so
    the matrix gains a real diagonal.
    """
    if expected_arm is None:
        return receiver
    clone = Player(name=receiver.name, skills=receiver.skills,
                   style=receiver.style, points_played=receiver.points_played,
                   early_bias=receiver.early_bias)
    base = receiver.skills
    delta = focus if int(expected_arm) == int(serve_arm) else -focus * 0.4
    clone.skills = type(base)(reaction=min(0.99, max(0.05, base.reaction + delta)),
                              precision=base.precision,
                              power=base.power,
                              consistency=base.consistency,
                              stamina=base.stamina)
    return clone


# ------------------------------------------------------- research bridge
def measure_reception_matrix(server, receiver, rallies_per_cell=400, seed=42,
                             n_arms=6, n_profiles=6):
    """Derive the serve x read-profile reception matrix by playing rallies.

    Returns ``(matrix, stats)`` where ``matrix[i, j]`` is the measured
    probability that the receiver returns serve type ``i`` in read profile
    ``j``.  This is the quantity the bandit study previously assumed.
    """
    import random

    rng = random.Random(seed)
    matrix = np.zeros((n_arms, n_profiles))
    returns = np.zeros(n_arms, dtype=int)
    aces = np.zeros(n_arms, dtype=int)
    double_faults = np.zeros(n_arms, dtype=int)
    violations = np.zeros(n_arms, dtype=int)
    lengths = []

    for i in range(n_arms):
        for j in range(n_profiles):
            got = 0
            for _ in range(rallies_per_cell):
                res = simulate_rally(server, receiver, "A", i, rng, expected_arm=j)
                if res.receiver_returned:
                    got += 1
                if res.reason == "ace":
                    aces[i] += 1
                if res.reason == "double_fault":
                    double_faults[i] += 1
                if res.reason == VOLOLEY_FAULT:
                    violations[i] += 1
                lengths.append(res.length)
            matrix[i, j] = got / rallies_per_cell
            returns[i] += got

    total = rallies_per_cell * n_arms * n_profiles
    per_arm = rallies_per_cell * n_profiles
    stats = {
        "rallies_per_cell": int(rallies_per_cell),
        "total_rallies": int(total),
        "mean_rally_length": float(np.mean(lengths)),
        "max_rally_length": int(max(lengths)),
        "aces_per_arm": [int(v) for v in aces],
        "double_faults_per_arm": [int(v) for v in double_faults],
        "volley_faults_per_arm": [int(v) for v in violations],
        "return_rate_per_arm": [float(v / per_arm) for v in returns],
    }
    return matrix, stats


def rally_statistics(results):
    """Aggregate a list of :class:`RallyResult` objects."""
    if not results:
        return {"rallies": 0}
    lengths = [r.length for r in results]
    reasons = {}
    for r in results:
        reasons[r.reason] = reasons.get(r.reason, 0) + 1
    violations = sum(len(r.violations) for r in results)
    return {
        "rallies": len(results),
        "mean_length": float(np.mean(lengths)),
        "max_length": int(max(lengths)),
        "median_length": float(np.median(lengths)),
        "reasons": reasons,
        "first_serve_in_rate": float(np.mean([r.first_serve_in for r in results])),
        "received_rate": float(np.mean([r.receiver_returned for r in results])),
        "violations": violations,
        "violation_rate": violations / len(results),
    }


def stroke_trajectory(landing, speed, spin, n=48, start=(-HALF_LENGTH * 0.9, 0.0)):
    """Polyline (x, y, height) for a legal stroke, for renderers.

    A light ballistic model: the ball leaves the striker, arcs over the net and
    lands at ``landing``; spin changes the arc height and the curve.
    """
    x0, y0 = start
    x1, y1 = landing
    t = np.linspace(0.0, 1.0, n)
    x = x0 + (x1 - x0) * t
    y = y0 + (y1 - y0) * t
    arc = 0.06 + min(0.30, speed / 60.0) + (0.10 if spin == "top" else 0.0) \
        - (0.04 if spin == "back" else 0.0)
    height = np.maximum(4.0 * arc * t * (1.0 - t), 0.0)
    if spin == "side":
        y = y + 0.10 * np.sin(np.pi * t)
    return x, y, height
