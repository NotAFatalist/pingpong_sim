"""Central configuration for the ping-pong serve-selection bandit simulation.

Everything is seeded so the whole study is reproducible.

Sections
--------
* randomness / problem / protocol  - the bandit stand itself (unchanged semantics)
                                      + run presets (full / --quick)
* serve taxonomy                    - the only place where an arm index meets a
                                      table-tennis word, shared by the simulator,
                                      the animation and the documentation
* match rules                       - ITTF game structure (best of 11 points)
* animation                         - render budget knobs for ``src/animation.py``
* paths                             - project-relative path resolution
"""
import os

# ---------------------------------------------------------------- randomness
SEED = 42  # single source of truth for reproducibility

# ------------------------------------------------------------------- problem
N_SERVE_TYPES = 6             # bandit arms: serve types the server can pick
N_ANTICIPATION_PROFILES = 6   # receiver read-states (columns of the matrix)

# Reception-success probabilities live inside [PROB_MIN, PROB_MAX]
PROB_MIN = 0.2
PROB_MAX = 0.9

# ------------------------------------------------------------------ protocol
N_RALLIES = 1_000_000         # rallies simulated per strategy
EPSILON = 0.1                 # exploration rate for epsilon-greedy
UCB_C = 2.0 ** 0.5            # UCB1 exploration constant (sqrt(2) for rewards in [0,1])

CHECKPOINT_EVERY = 1000       # store convergence curves / learning snapshots every N rallies

# --------------------------------------------------------------- run presets
# `--quick` presets keep the whole pipeline scriptable in seconds (CI, tests)
# without touching the numbers of the published 10^6-rally study.
N_RALLIES_QUICK = 20_000      # rallies per strategy under `--quick`
CHECKPOINT_EVERY_QUICK = 500  # snapshot spacing under `--quick`
N_GAMES = 2_000               # games per strategy in the match-level study
N_GAMES_QUICK = 200           # games per strategy under `--quick`
N_REPLICATIONS = 1            # independent replications of the whole study

# ------------------------------------------------------------ seed plumbing
# Every stream in the project is derived from SEED through these two strides so
# that `run_simulation.py`, `visualize_rally.py`, `run_match_simulation.py` and
# the tests all address the *same* episode with the same numbers.
STRATEGY_SEED_STRIDE = 7919   # strategy k -> SEED + STRIDE * (k + 1)
ENV_SEED_OFFSET = 104_729     # common-random-numbers stream shared by all strategies

# ------------------------------------------------------------ serve taxonomy
# Arm index -> sport name.  Order matters: index i is row i of the probability
# matrix and the name is what every renderer and report prints.
SERVE_NAMES = [
    "Topspin",      # 0 - heavy forward rotation, arcs high, kicks forward off the bounce
    "Backspin",     # 1 - backward rotation, floats long and checks up off the bounce
    "Side-spin",    # 2 - lateral rotation, curves in flight, kicks the other way off the bounce
    "Short push",   # 3 - short low serve that must bounce twice near the net
    "Long fast",    # 4 - flat, fast, deep serve with minimal air time
    "No-spin",      # 5 - neutral float, medium length, no Magnus deviation
]

SERVE_DESCRIPTIONS = {
    0: "heavy topspin, high arc, forward kick after the bounce",
    1: "backspin, floats long and slows down on the bounce",
    2: "side spin, curves sideways in flight and reverses off the bounce",
    3: "short and low, bounces twice close to the net",
    4: "flat and fast, deep landing, minimal air time",
    5: "neutral float, medium length, no Magnus deviation",
}


def serve_name(index):
    """Sport name of serve/arm `index` (wraps around for robustness)."""
    return SERVE_NAMES[int(index) % len(SERVE_NAMES)]


def serve_names(n=None):
    """First `n` serve names (all of them by default)."""
    return list(SERVE_NAMES[:n]) if n is not None else list(SERVE_NAMES)


# ----------------------------------------------------------- match structure
# ITTF Laws 2.11 (rotation) and 2.13 (a game is won by 11 points, 2 clear).
MATCH_POINTS_TO_WIN = 11      # a game ends at 11 points ...
MATCH_SERVE_ROTATION = 2      # ... the serve changes hands every two points ...
MATCH_DEUCE_FROM = 10         # ... from 10-10 the serve changes every single point
MATCH_WIN_BY = 2              # ... and the winner needs a 2-point lead

# ---------------------------------------------------------------- animation
ANIM_FPS = 25                 # frames per second for every exported animation
RALLY_FRAMES = 96             # frames spent on one recorded rally (per episode)
RALLY_PATH_SAMPLES = 240      # resolution of each ball-flight arc
LEARNING_FRAMES = 140         # frames in the learning animation after thinning
BETA_PANEL_YMAX = 60.0        # y-clip for the Beta-posterior panel (peaks are huge late)
ANIM_FIG_DPI = 110            # DPI used when a writer does not fix it

# ---------------------------------------------------------- table geometry
# ITTF dimensions, shared by every renderer and by the documentation.
TABLE_LENGTH = 2.74           # m, end line to end line
TABLE_WIDTH = 1.525           # m, side line to side line
NET_HEIGHT = 0.1525           # m, the net is 15.25 cm high
GRID_STEP = 0.25              # m, light grid drawn on the table surface
BALL_RADIUS = 0.02            # m, 40 mm ball

# --------------------------------------------------------------------- paths
DATA_DIR = "data"
RESULTS_DIR = "results"
PLOTS_DIR = os.path.join(RESULTS_DIR, "plots")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def abspath(*parts):
    """Absolute path built from the project root (works from any cwd)."""
    return os.path.join(PROJECT_ROOT, *parts)


def resolve_dir(path):
    """Resolve a possibly relative directory against the project root."""
    return path if os.path.isabs(path) else abspath(path)
