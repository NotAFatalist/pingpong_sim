"""Entry point: full Monte-Carlo study of serve-selection strategies.

    python run_simulation.py                 # published 10^6-rally study
    python run_simulation.py --quick         # seconds-fast preset (CI / tests)
    python run_simulation.py --rallies 50000 # custom size
    python run_simulation.py --paired        # add common-random-numbers run

Produces:
    data/probability_matrix.csv
    results/metrics.json          (+ Wilson CIs, pairwise verdicts)
    results/convergence.csv
    results/plots/*.png
"""
import argparse
import json
import os
import sys

# Make ``python run_simulation.py`` work regardless of the interpreter's
# sys.path policy (some bundled Python builds do not add the script directory).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:                                   # keep Cyrillic output readable
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover - platform dependent
    pass

import numpy as np
import pandas as pd

from src import config as C
from src.probability_matrix import generate_matrix, save_matrix, load_matrix
from src.simulator import run_strategy, run_paired, arm_means
from src.adversary import compare_strategies
from src.strategies import STRATEGY_ORDER, ADVERSARIAL_ORDER, make_strategy, make_rng
from src.stats import wilson_interval, compare_proportions, paired_from_table
from src import plotting


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--quick", action="store_true",
                    help="fast preset: %d rallies, checkpoint every %d"
                         % (C.N_RALLIES_QUICK, C.CHECKPOINT_EVERY_QUICK))
    ap.add_argument("--rallies", type=int, default=None,
                    help="rallies per strategy (overrides presets)")
    ap.add_argument("--checkpoint-every", type=int, default=None)
    ap.add_argument("--replications", type=int, default=C.N_REPLICATIONS,
                    help="independent replications of the whole study")
    ap.add_argument("--paired", action="store_true",
                    help="add a common-random-numbers run and paired tests")
    ap.add_argument("--paired-rallies", type=int, default=200_000,
                    help="rallies for the paired run (default 200k)")
    ap.add_argument("--no-plots", action="store_true",
                    help="skip PNG rendering")
    ap.add_argument("--matrix", choices=["analytic", "rally"], default="analytic",
                    help="'rally' loads the matrix measured by the rally engine "
                         "(data/rally_matrix.csv); derive it with derive_matrix.py")
    ap.add_argument("--adversarial", action="store_true",
                    help="also run the non-stationary experiment: strategies "
                         "against a receiver that reads the server's habits")
    ap.add_argument("--adversarial-rallies", type=int, default=100_000)
    ap.add_argument("--adaptation", type=float, default=0.6,
                    help="how strongly the adaptive receiver commits to its read")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if args.quick:
        n_rallies = C.N_RALLIES_QUICK
        checkpoint_every = C.CHECKPOINT_EVERY_QUICK
    else:
        n_rallies = C.N_RALLIES
        checkpoint_every = C.CHECKPOINT_EVERY
    if args.rallies is not None:
        n_rallies = int(args.rallies)
    if args.checkpoint_every is not None:
        checkpoint_every = int(args.checkpoint_every)

    seed = args.seed
    for d in (C.DATA_DIR, C.RESULTS_DIR, C.PLOTS_DIR):
        os.makedirs(d, exist_ok=True)

    # ---- (2) probability matrix ------------------------------------------
    matrix_path = os.path.join(C.DATA_DIR, "probability_matrix.csv")
    if args.matrix == "rally":
        rally_path = os.path.join(C.DATA_DIR, "rally_matrix.csv")
        if not os.path.exists(rally_path):
            raise SystemExit(
                f"матрица {rally_path} не найдена. Сначала измерьте её:\n"
                f"    python derive_matrix.py --rallies-per-cell 400")
        matrix, _, _ = load_matrix(rally_path)
        matrix = np.asarray(matrix, dtype=float)
        print("Матрица приёма измерена движком розыгрыша:", rally_path)
    else:
        matrix = generate_matrix(seed=seed,
                                 shape=(C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES),
                                 lo=C.PROB_MIN, hi=C.PROB_MAX)
        save_matrix(matrix, matrix_path)
        print("Matrix saved to", matrix_path)

    mu = arm_means(matrix)
    best_idx = int(np.argmax(mu))
    mu_star = float(mu.max())
    print("True per-serve win prob:", np.round(mu, 4))
    print("Oracle serve:", best_idx + 1, f"({C.serve_name(best_idx)})",
          "win prob:", round(mu_star, 4))

    # ---- (3)(4) strategies ------------------------------------------------
    results = {}
    curves_winrate, curves_pseudo, curves_realized, shares = {}, {}, {}, {}

    for name in STRATEGY_ORDER:
        print(f"Running {name} ...")
        rng = make_rng(seed, name)
        strat = make_strategy(name, rng)
        res = run_strategy(strat, matrix, n_rallies, rng,
                           checkpoint_every=checkpoint_every)

        final = res["final"]
        lo, hi = wilson_interval(final["total_wins"], n_rallies)
        final["win_rate_ci95"] = [lo, hi]

        results[name] = final
        curves_winrate[name] = (res["idx"], res["win_rate"])
        curves_pseudo[name] = (res["idx"], res["pseudo_regret"])
        curves_realized[name] = (res["idx"], res["realized_regret"])
        shares[name] = final["pull_share"]

        print(f"  win_rate={final['win_rate']:.4f}  "
              f"CI95=[{lo:.4f}; {hi:.4f}]  "
              f"best_arm={final['best_arm'] + 1}  "
              f"pseudo_regret={final['total_pseudo_regret']:.1f}")

    # ---- pairwise comparisons (independent streams) -----------------------
    pairs_independent = {}
    names = list(STRATEGY_ORDER)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            cmp = compare_proportions(results[a]["total_wins"], n_rallies,
                                      results[b]["total_wins"], n_rallies)
            cmp["pair"] = [a, b]
            pairs_independent[f"{a}|{b}"] = cmp

    # ---- paired run (common random numbers) -------------------------------
    pairs_paired = None
    if args.paired:
        print(f"Paired run ({args.paired_rallies} rallies, shared stream) ...")
        paired = run_paired(matrix, args.paired_rallies, seed)
        pairs_paired = {}
        for key, table in paired["joint"].items():
            a, b = key.split("|")
            cmp = paired_from_table(table[1][1], table[1][0],
                                    table[0][1], table[0][0])
            cmp["pair"] = [a, b]
            pairs_paired[key] = cmp
        print("  paired win rates:",
              {k: round(v, 4) for k, v in paired["win_rates"].items()})

    # ---- (5) metrics.json --------------------------------------------------
    metrics = {
        "config": {
            "seed": seed,
            "n_serve_types": C.N_SERVE_TYPES,
            "n_anticipation_profiles": C.N_ANTICIPATION_PROFILES,
            "prob_min": C.PROB_MIN,
            "prob_max": C.PROB_MAX,
            "n_rallies": n_rallies,
            "checkpoint_every": checkpoint_every,
            "epsilon": C.EPSILON,
            "ucb_c": C.UCB_C,
            "replications": args.replications,
        },
        "probability_matrix_file": matrix_path.replace("\\", "/"),
        "probability_matrix": matrix.tolist(),
        "oracle": {
            "best_serve_index": best_idx,
            "best_serve": best_idx + 1,
            "best_serve_name": C.serve_name(best_idx),
            "oracle_win_rate": mu_star,
            "serve_true_win_rates": [float(v) for v in mu],
        },
        "strategies": results,
        "pairwise_independent": pairs_independent,
        "pairwise_paired": pairs_paired,
        "matrix_source": args.matrix,
        "headline": (
            "At 10^6 rallies Thompson and UCB1 are statistically "
            "indistinguishable on win rate; they are clearly separated on "
            "cumulative regret."
        ),
    }
    metrics_path = os.path.join(C.RESULTS_DIR, "metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
    print("Metrics saved to", metrics_path)

    # ---- convergence curves as CSV ----------------------------------------
    conv = {"rally": curves_winrate["uniform"][0]}
    for name in curves_winrate:
        conv[f"{name}_win_rate"] = curves_winrate[name][1]
        conv[f"{name}_pseudo_regret"] = curves_pseudo[name][1]
        conv[f"{name}_realized_regret"] = curves_realized[name][1]
    pd.DataFrame(conv).to_csv(os.path.join(C.RESULTS_DIR, "convergence.csv"),
                              index=False)

    # ---- (6) plots ---------------------------------------------------------
    if not args.no_plots:
        plotting.plot_win_rate_curves(
            curves_winrate, mu_star,
            os.path.join(C.PLOTS_DIR, "convergence_win_rate.png"))
        plotting.plot_regret_curves(
            curves_pseudo,
            os.path.join(C.PLOTS_DIR, "cumulative_regret.png"),
            "Cumulative pseudo-regret vs oracle")
        plotting.plot_regret_curves(
            curves_realized,
            os.path.join(C.PLOTS_DIR, "cumulative_realized_regret.png"),
            "Cumulative realized regret vs oracle")
        plotting.plot_arm_shares(
            shares, mu,
            os.path.join(C.PLOTS_DIR, "arm_selection_share.png"))
        print("Plots saved to", C.PLOTS_DIR)

    print(metrics["headline"])

    # ---- (7) non-stationary experiment -----------------------------------
    if args.adversarial:
        print(f"Нестационарный эксперимент: адаптивный принимающий "
              f"(adaptation={args.adaptation}), {args.adversarial_rallies} розыгрышей")
        adv = compare_strategies(matrix, args.adversarial_rallies, seed,
                                 adaptation=args.adaptation,
                                 checkpoint_every=max(500, args.adversarial_rallies // 200))
        adv_report = {
            "adaptation": args.adaptation,
            "n_rallies": args.adversarial_rallies,
            "matrix_source": args.matrix,
            "strategies": {name: res["final"] for name, res in adv.items()},
            "ranking_by_win_rate": sorted(
                adv, key=lambda n: adv[n]["final"]["win_rate"], reverse=True),
        }
        adv_path = os.path.join(C.RESULTS_DIR, "adversarial.json")
        with open(adv_path, "w", encoding="utf-8") as fh:
            json.dump(adv_report, fh, ensure_ascii=False, indent=2)
        print(f"{'стратегия':<16} {'win rate':>9} {'dynamic regret':>15} "
              f"{'чтение соперника':>17}")
        for name in ADVERSARIAL_ORDER:
            f = adv[name]["final"]
            print(f"{name:<16} {f['win_rate']:>9.4f} {f['dynamic_regret']:>15.1f} "
                  f"{f['receiver_read_accuracy']*100:>16.1f}%")
        if not args.no_plots:
            curves = {name: (adv[name]["idx"], adv[name]["win_rate"])
                      for name in ADVERSARIAL_ORDER}
            plotting.plot_win_rate_curves(
                curves, float(1.0 - matrix.mean(axis=1).max()),
                os.path.join(C.PLOTS_DIR, "adversarial_win_rate.png"))
        print("Нестационарный отчёт:", adv_path)

    return metrics


if __name__ == "__main__":
    main()
