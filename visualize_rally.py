"""Animate one recorded rally of a real run (top view + ball-height profile).

The script runs a short real simulation, records the episode you ask for and
replays it: the serve shown is the serve the strategy actually chose, the
outcome shown is the outcome the simulator actually produced.  Nothing is
re-randomised here - the animation is a replay of the run, reproducible from
``(seed, strategy, episode index)``.

    python visualize_rally.py                          # thompson, episode 1
    python visualize_rally.py --strategy ucb1 --episode 50
    python visualize_rally.py --rallies 5000 --episode 4999
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import config as C
from src.probability_matrix import generate_matrix
from src.simulator import run_strategy
from src.strategies import STRATEGY_ORDER, make_strategy, make_rng
from src.animation import animate_rally


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strategy", choices=list(STRATEGY_ORDER),
                    default="thompson")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--rallies", type=int, default=5_000,
                    help="length of the real run the episode comes from")
    ap.add_argument("--episode", type=int, default=1,
                    help="1-based rally index to replay")
    ap.add_argument("--out", default=None,
                    help="output path (default results/rally_animation.gif)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    n = max(args.rallies, args.episode)
    episode_idx = max(1, min(args.episode, n))

    matrix = generate_matrix(seed=args.seed,
                             shape=(C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES),
                             lo=C.PROB_MIN, hi=C.PROB_MAX)

    rng = make_rng(args.seed, args.strategy)
    strat = make_strategy(args.strategy, rng)
    res = run_strategy(strat, matrix, n, rng,
                       checkpoint_every=max(n, 1),
                       trace_range=(episode_idx, episode_idx))

    trace = res["trace"]
    if not trace:
        raise SystemExit(f"episode {episode_idx} was not recorded "
                         f"(run length {n})")
    episode = trace[0]

    out = args.out or os.path.join(C.RESULTS_DIR, "rally_animation.gif")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    path = animate_rally(episode, out,
                         strategy_name=args.strategy,
                         episode_index=episode_idx)
    print(f"episode      : {episode['t']} (serve #{episode['arm'] + 1} "
          f"{C.serve_name(episode['arm'])})")
    print(f"P(return)    : {episode['p_return']:.2f}")
    print(f"outcome      : "
          f"{'SERVER wins the point' if episode['reward'] else 'RECEIVER wins'}")
    print(f"animation    : {path}")
    return path


if __name__ == "__main__":
    main()
