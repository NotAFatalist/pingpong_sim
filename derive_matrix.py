"""Measure the reception matrix by playing rallies (research bridge).

The original study *assumed* a 6x6 matrix of reception probabilities.  This
script derives it: two modelled players play thousands of rallies and we count
how often the receiver returns each serve type while anticipating a particular
serve.  The result is the same shape the bandit study consumes, but every cell
now has a mechanism behind it.

    python derive_matrix.py --rallies-per-cell 400
    python derive_matrix.py --out data/rally_matrix.csv
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

import numpy as np

from src import config as C
from src.player import make_player
from src.probability_matrix import load_matrix, save_matrix
from src.rally import measure_reception_matrix


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rallies-per-cell", type=int, default=400)
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--out", default=os.path.join(C.DATA_DIR, "rally_matrix.csv"))
    ap.add_argument("--compare", default=os.path.join(C.DATA_DIR, "probability_matrix.csv"))
    ap.add_argument("--json-out", default=os.path.join(C.RESULTS_DIR, "matrix_comparison.json"))
    ap.add_argument("--server-level", type=float, default=0.70)
    ap.add_argument("--receiver-level", type=float, default=0.62)
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    server = make_player("Server", args.server_level, "attacker")
    receiver = make_player("Receiver", args.receiver_level, "balanced")

    print(f"Разыгрываем {args.rallies_per_cell} розыгрышей на каждую из 36 ячеек "
          f"({args.rallies_per_cell * 36} всего) ...")
    matrix, stats = measure_reception_matrix(server, receiver,
                                             rallies_per_cell=args.rallies_per_cell,
                                             seed=args.seed)

    os.makedirs(C.DATA_DIR, exist_ok=True)
    save_matrix(matrix, args.out)
    print(f"Измеренная матрица сохранена: {args.out}")

    mu_rally = 1.0 - matrix.mean(axis=1)

    report = {
        "rallies_per_cell": args.rallies_per_cell,
        "seed": args.seed,
        "server_level": args.server_level,
        "receiver_level": args.receiver_level,
        "measured_matrix": matrix.tolist(),
        "measured_win_rates": [float(v) for v in mu_rally],
        "stats": stats,
    }

    print("\nИзмеренная матрица (строки — тип подачи, столбцы — какую подачу ждёт принимающий):")
    for i, row in enumerate(matrix):
        print(f"  {C.serve_name(i):<11} " + "  ".join(f"{v:.3f}" for v in row))

    print("\nСредняя длина розыгрыша: %.2f удара (максимум %d)"
          % (stats["mean_rally_length"], stats["max_rally_length"]))
    print("Эйсы по подачам      :", stats["aces_per_arm"])
    print("Двойные ошибки       :", stats["double_faults_per_arm"])

    if os.path.exists(args.compare):
        analytic, _, _ = load_matrix(args.compare)
        diff = np.abs(matrix - analytic)
        corr = float(np.corrcoef(matrix.ravel(), analytic.ravel())[0, 1])
        print("\nСравнение с аналитической матрицей (data/probability_matrix.csv):")
        print(f"  максимальное расхождение : {diff.max():.3f}")
        print(f"  среднеквадратичное (RMSE): {float(np.sqrt((diff ** 2).mean())):.3f}")
        print(f"  корреляция Пирсона       : {corr:+.3f}")
        mu_analytic = 1.0 - analytic.mean(axis=1)
        print("\n  тип подачи   | mu аналит. | mu измер. | разница")
        for i in range(len(mu_rally)):
            print(f"  {C.serve_name(i):<11}  |  {mu_analytic[i]:.3f}   |  {mu_rally[i]:.3f}  "
                  f"| {mu_rally[i] - mu_analytic[i]:+.3f}")
        best_rally = int(np.argmax(mu_rally))
        best_analytic = int(np.argmax(mu_analytic))
        print(f"\n  лучшая подача: измеренная — {C.serve_name(best_rally)}, "
              f"аналитическая — {C.serve_name(best_analytic)} "
              f"({'совпала' if best_rally == best_analytic else 'не совпала'})")
        report["comparison"] = {
            "max_abs_diff": float(diff.max()),
            "rmse": float(np.sqrt((diff ** 2).mean())),
            "correlation": corr,
            "best_serve_measured": best_rally,
            "best_serve_analytic": best_analytic,
            "mu_measured": [float(v) for v in mu_rally],
            "mu_analytic": [float(v) for v in mu_analytic],
        }

    os.makedirs(C.RESULTS_DIR, exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"\nОтчёт: {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
