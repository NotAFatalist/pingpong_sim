"""Before/after figure for the ball-trajectory fix.

    python make_continuity_figure.py

Draws one long rally twice: with the old rule (every stroke restarted at the
striker's base position, which made the ball jump between strokes) and with the
fixed rule (each stroke starts exactly where the previous one landed).  The
figure marks the jumps of the old build so the fix is visible at a glance.

Style follows the restrained scientific register: grey-blue palette, thin
tracing, no decoration that could hide the geometry.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src import config as C
from src.matchplay import play_match
from src.rally import stroke_trajectory

INK = "#1d2733"
PAPER = "#f4f6f8"
OLD = "#b4483c"
NEW = "#2f6f9f"
GRID = "#c9d3dc"


def paths_for(point, continuous):
    """Build stroke paths either continuously (fixed) or from the base (old)."""
    paths, prev_end = [], None
    for s in point["strokes"]:
        striker = s["player"]
        if continuous and prev_end is not None:
            start = prev_end
        else:
            start = (-C.TABLE_LENGTH / 2 - 0.06, 0.0) if striker == "A" \
                else (C.TABLE_LENGTH / 2 + 0.06, 0.0)
        landing = (float(s["landing"][0]), float(s["landing"][1]))
        x, y, h = stroke_trajectory(landing, s["speed"], s["spin"], n=60, start=start)
        paths.append((x, y))
        prev_end = landing
    return paths


def gaps(paths):
    out = []
    for i in range(len(paths) - 1):
        d = float(np.hypot(paths[i][0][-1] - paths[i + 1][0][0],
                           paths[i][1][-1] - paths[i + 1][1][0]))
        out.append(d)
    return out


def draw(ax, paths, colour, label, mark_gaps=False):
    hl, hw = C.TABLE_LENGTH / 2, C.TABLE_WIDTH / 2
    ax.add_patch(plt.Rectangle((-hl, -hw), C.TABLE_LENGTH, C.TABLE_WIDTH,
                               facecolor="#e8edf1", edgecolor=GRID, linewidth=1))
    ax.plot([0, 0], [-hw, hw], color="#9aa7b4", lw=1.6)
    for i, (x, y) in enumerate(paths, start=1):
        ax.plot(x, y, color=colour, lw=1.3, alpha=0.9,
                label=label if i == 1 else None)
        ax.plot([x[0]], [y[0]], marker="o", ms=3, color=colour)
        ax.plot([x[-1]], [y[-1]], marker="s", ms=3, color=colour, alpha=0.7)
    if mark_gaps:
        for i in range(len(paths) - 1):
            ax.annotate("", xy=(paths[i + 1][0][0], paths[i + 1][1][0]),
                        xytext=(paths[i][0][-1], paths[i][1][-1]),
                        arrowprops=dict(arrowstyle="->", color=OLD, lw=1.4,
                                        linestyle=(0, (3, 2))))
    ax.set_aspect("equal")
    ax.set_xlim(-hl - 0.35, hl + 0.35)
    ax.set_ylim(-hw - 0.25, hw + 0.25)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(GRID)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.path.join(C.RESULTS_DIR, "continuity_before_after.png"))
    ap.add_argument("--seed", type=int, default=C.SEED)
    args = ap.parse_args(argv)

    outcome = play_match("thompson", "hard", "table_tennis", seed=args.seed,
                         best_of=3, save=False)
    point = max(outcome.points, key=lambda p: len(p["strokes"]))

    old_paths = paths_for(point, continuous=False)
    new_paths = paths_for(point, continuous=True)
    old_gaps, new_gaps = gaps(old_paths), gaps(new_paths)

    plt.rcParams.update({"font.family": "DejaVu Sans", "figure.facecolor": PAPER,
                         "axes.facecolor": PAPER, "text.color": INK,
                         "axes.labelcolor": INK, "xtick.color": INK,
                         "ytick.color": INK})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=120)
    fig.suptitle(f"Непрерывность траектории мяча · розыгрыш из {len(point['strokes'])} ударов",
                 fontsize=13, fontweight="bold", color=INK)

    draw(axes[0], old_paths, OLD, "до правки: старт от позиции бьющего", mark_gaps=True)
    axes[0].set_title(f"ДО: разрыв на стыках до {max(old_gaps):.2f} м, "
                      f"суммарно {sum(old_gaps):.2f} м",
                      fontsize=11, color=OLD)
    draw(axes[1], new_paths, NEW, "после правки: старт в точке приземления")
    axes[1].set_title(f"ПОСЛЕ: максимальный разрыв {max(new_gaps)*1000:.2f} мм",
                      fontsize=11, color=NEW)

    for ax in axes:
        ax.legend(loc="upper left", fontsize=9, frameon=False)

    fig.tight_layout()
    fig.savefig(args.out, facecolor=PAPER)
    plt.close(fig)

    print(f"розыгрыш     : {len(point['strokes'])} ударов (очко {point['n']})")
    print(f"разрывы ДО   : max {max(old_gaps):.3f} м, всего {sum(old_gaps):.3f} м")
    print(f"разрывы ПОСЛЕ: max {max(new_gaps)*1000:.4f} мм, всего {sum(new_gaps)*1000:.4f} мм")
    print(f"рисунок      : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
