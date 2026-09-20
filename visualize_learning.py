"""Animate the learning process of one strategy (the "training film").

    python visualize_learning.py                       # thompson, 20k rallies
    python visualize_learning.py --strategy ucb1 --rallies 100000
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import config as C
from src.probability_matrix import generate_matrix
from src.simulator import run_strategy, arm_means
from src.strategies import STRATEGY_ORDER, make_strategy, make_rng
from src.animation import animate_learning


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strategy", choices=list(STRATEGY_ORDER),
                    default="thompson")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--rallies", type=int, default=20_000)
    ap.add_argument("--checkpoint-every", type=int, default=None)
    ap.add_argument("--out", default=None,
                    help="output path (default results/learning_animation.gif)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    checkpoint = args.checkpoint_every or max(100, args.rallies // 200)

    matrix = generate_matrix(seed=args.seed,
                             shape=(C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES),
                             lo=C.PROB_MIN, hi=C.PROB_MAX)
    mu = arm_means(matrix)

    rng = make_rng(args.seed, args.strategy)
    strat = make_strategy(args.strategy, rng)
    res = run_strategy(strat, matrix, args.rallies, rng,
                       checkpoint_every=checkpoint)

    out = args.out or os.path.join(C.RESULTS_DIR, "learning_animation.gif")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    path = animate_learning(res["history"], out,
                            strategy_name=args.strategy,
                            mu=mu, mu_star=float(mu.max()))
    print(f"strategy     : {args.strategy}")
    print(f"rallies      : {args.rallies:,} (snapshot every {checkpoint})")
    print(f"final winrate: {res['final']['win_rate']:.4f}")
    print(f"animation    : {path}")
    return path


if __name__ == "__main__":
    main()
