"""Match-level study: probability of winning a game to 11 points.

    python run_match_simulation.py                # 2000 games per strategy
    python run_match_simulation.py --quick        # 200 games per strategy
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import config as C
from src.probability_matrix import generate_matrix
from src.match import run_match_study


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--games", type=int, default=C.N_GAMES,
                    help="games per strategy")
    ap.add_argument("--quick", action="store_true",
                    help=f"fast preset: {C.N_GAMES_QUICK} games per strategy")
    ap.add_argument("--out", default=None,
                    help="output path (default results/match_metrics.json)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    n_games = C.N_GAMES_QUICK if args.quick else args.games

    matrix = generate_matrix(seed=args.seed,
                             shape=(C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES),
                             lo=C.PROB_MIN, hi=C.PROB_MAX)

    results = run_match_study(matrix, n_games, args.seed)

    out = args.out or os.path.join(C.RESULTS_DIR, "match_metrics.json")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    payload = {
        "config": {
            "seed": args.seed,
            "games_per_strategy": n_games,
            "points_to_win": C.MATCH_POINTS_TO_WIN,
            "serve_rotation": C.MATCH_SERVE_ROTATION,
            "deuce_from": C.MATCH_DEUCE_FROM,
            "win_by": C.MATCH_WIN_BY,
        },
        "game_win_probability": results,
        "assumption": (
            "The opponent serves uniformly and never adapts; the strategy "
            "keeps its learning state across games, i.e. this measures a "
            "learned server over a season of games."
        ),
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    print(f"Games per strategy: {n_games}")
    for name, r in results.items():
        lo, hi = r["game_win_ci95"]
        print(f"  {name:<15} P(win game) = {r['game_win_prob']:.4f}  "
              f"CI95=[{lo:.4f}; {hi:.4f}]")
    print("Saved to", out)
    return payload


if __name__ == "__main__":
    main()
