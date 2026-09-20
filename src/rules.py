"""Scoring and refereeing: two interchangeable rule sets.

``TableTennisRules`` implements ITTF match play (the project's native sport):
a game is won with 11 points and a two-point lead, the serve changes hands
every two points and every point from 10-10, and the match is best of N games.

``TennisRules`` implements ITF scoring as used in lawn tennis: 0/15/30/40 with
deuce and advantage, a game needs a two-point lead, a set is won with six games
and a two-game margin, and 6-6 goes to a tie-break to seven points.

Both expose the same small interface, so the match driver, the ledger and the
renderers do not care which rule set is in play.
"""
from dataclasses import dataclass, field

from . import config as C

TENNIS_POINT_LABELS = ["0", "15", "30", "40"]


@dataclass
class MatchState:
    rules: str = "table_tennis"
    points: list = field(default_factory=lambda: [0, 0])
    games: list = field(default_factory=lambda: [0, 0])
    sets: list = field(default_factory=lambda: [0, 0])
    server: str = "A"
    points_this_game: int = 0        # used for the serve rotation
    tiebreak: bool = False
    over: bool = False
    winner: str = None
    events: list = field(default_factory=list)
    history: list = field(default_factory=list)   # per-point snapshots

    def snapshot(self):
        """Serialisable view of the score, for HUD, video and the ledger."""
        return {
            "points": list(self.points),
            "games": list(self.games),
            "sets": list(self.sets),
            "server": self.server,
            "tiebreak": self.tiebreak,
            "text": None,      # filled in by the rule set
        }


def _other(side):
    return "B" if side == "A" else "A"


class TableTennisRules:
    """ITTF: game to 11 (two-point lead), serve every two points, best of N."""

    name = "table_tennis"
    points_to_win = C.MATCH_POINTS_TO_WIN          # 11
    win_by = C.MATCH_WIN_BY                        # 2
    serve_rotation = C.MATCH_SERVE_ROTATION        # 2
    deuce_from = C.MATCH_DEUCE_FROM                # 10
    games_to_win = 3                               # best of five

    # ------------------------------------------------------------- lifecycle
    def new_state(self, server="A"):
        st = MatchState(rules=self.name, server=server)
        st.events.append(f"MATCH START (best of {self.games_to_win * 2 - 1} games, "
                         f"to {self.points_to_win})")
        return st

    def award_point(self, state, winner):
        """Award one point; returns the list of events this point produced."""
        events = []
        idx = 0 if winner == "A" else 1
        state.points[idx] += 1
        state.points_this_game += 1
        a, b = state.points
        events.append(f"point {winner} ({a}:{b})")

        deuce = a >= self.deuce_from and b >= self.deuce_from
        need = state.points_this_game >= (1 if deuce else self.serve_rotation)
        if need and not self._game_won(state):
            state.server = _other(state.server)
            state.points_this_game = 0
            events.append(f"serve -> {state.server}")

        if self._game_won(state):
            gidx = 0 if a > b else 1
            state.games[gidx] += 1
            won_by = "A" if gidx == 0 else "B"
            events.append(f"GAME {won_by} ({a}:{b}) - games {state.games[0]}:{state.games[1]}")
            state.points = [0, 0]
            state.points_this_game = 0
            state.server = _other(state.server)
            state.tiebreak = False
            if state.games[gidx] >= self.games_to_win:
                state.over = True
                state.winner = won_by
                events.append(f"MATCH {won_by} (sets/games {state.games[0]}:{state.games[1]})")
        return events

    def _game_won(self, state):
        a, b = state.points
        return (a >= self.points_to_win or b >= self.points_to_win) \
            and abs(a - b) >= self.win_by

    def is_over(self, state):
        return state.over

    def winner(self, state):
        return state.winner

    def describe(self, state):
        a, b = state.points
        return f"{a}:{b} (games {state.games[0]}:{state.games[1]}, serve {state.server})"


class TennisRules:
    """ITF: 0/15/30/40, deuce and advantage, six-game sets, tie-break to 7."""

    name = "tennis"
    games_to_win_set = 6
    sets_to_win = 2                      # best of three sets
    tiebreak_to = 7

    def new_state(self, server="A"):
        st = MatchState(rules=self.name, server=server)
        st.events.append("MATCH START (best of 3 sets, advantage scoring)")
        return st

    def award_point(self, state, winner):
        events = []
        idx = 0 if winner == "A" else 1
        state.points[idx] += 1
        state.points_this_game += 1
        a, b = state.points
        events.append(f"point {winner} ({self.point_label(state, state.server)})")

        if self._game_won(state):
            gidx = 0 if a > b else 1
            state.games[gidx] += 1
            won_by = "A" if gidx == 0 else "B"
            events.append(f"GAME {won_by} - games {state.games[0]}:{state.games[1]}")
            state.points = [0, 0]
            state.points_this_game = 0
            state.tiebreak = False
            state.server = _other(state.server)
            events.extend(self._check_set(state, won_by))
        elif state.tiebreak:
            # in a tie-break the serve changes after the first point, then every two
            if state.points_this_game == 1 or state.points_this_game % 2 == 0:
                state.server = _other(state.server)
        return events

    def _check_set(self, state, won_by):
        events = []
        gidx = 0 if won_by == "A" else 1
        g = state.games
        if (g[gidx] >= self.games_to_win_set and abs(g[0] - g[1]) >= 2) or g[gidx] == 7:
            state.sets[gidx] += 1
            events.append(f"SET {won_by} ({g[0]}:{g[1]}) - sets "
                          f"{state.sets[0]}:{state.sets[1]}")
            state.games = [0, 0]
            if state.sets[gidx] >= self.sets_to_win:
                state.over = True
                state.winner = won_by
                events.append(f"MATCH {won_by} (sets {state.sets[0]}:{state.sets[1]})")
        elif g[0] == self.games_to_win_set and g[1] == self.games_to_win_set:
            state.tiebreak = True
            events.append("TIE-BREAK")
        return events

    def _game_won(self, state):
        a, b = state.points
        if state.tiebreak:
            return (a >= self.tiebreak_to or b >= self.tiebreak_to) and abs(a - b) >= 2
        if a >= 4 or b >= 4:                     # 40-40 then advantage
            return abs(a - b) >= 2
        return False

    def is_over(self, state):
        return state.over

    def winner(self, state):
        return state.winner

    def point_label(self, state, server):
        a, b = state.points
        if state.tiebreak:
            return f"{a}:{b}"
        if a >= 3 and b >= 3:
            if a == b:
                return "40:40 (deuce)"
            return "AD:40" if a > b else "40:AD"
        return f"{TENNIS_POINT_LABELS[min(a, 3)]}:{TENNIS_POINT_LABELS[min(b, 3)]}"

    def describe(self, state):
        return (f"{self.point_label(state, state.server)} "
                f"(games {state.games[0]}:{state.games[1]}, "
                f"sets {state.sets[0]}:{state.sets[1]}, serve {state.server})")


RULES = {"table_tennis": TableTennisRules, "tennis": TennisRules}


def get_rules(name="table_tennis"):
    """Factory used by the CLIs (``--rules table_tennis|tennis``)."""
    try:
        return RULES[name]()
    except KeyError as exc:
        raise ValueError(f"unknown rules {name!r}; expected one of {list(RULES)}") from exc
