"""Convergence plots for the serve-selection strategies (dark cinematic theme)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import config as C
from .animation import BG, LINE, TXT, MUTED, ACCENT, SERVE_COLORS

STRATEGY_COLORS = {
    "uniform": "#8b98a5",
    "epsilon_greedy": "#4cc2ff",
    "ucb1": "#d2a8ff",
    "thompson": "#7ee787",
}


def _style(ax):
    ax.set_facecolor(BG)
    ax.grid(alpha=0.2, color=LINE)
    ax.tick_params(colors=MUTED)
    for s in ax.spines.values():
        s.set_color(LINE)


def plot_win_rate_curves(curves, oracle_win_rate, out_path):
    """Cumulative win-rate over rallies, all strategies + oracle line."""
    fig = plt.figure(figsize=(10, 6), dpi=C.ANIM_FIG_DPI)
    fig.patch.set_facecolor(BG)
    ax = fig.add_subplot(111)
    ax.set_facecolor(BG)
    for name, (idx, wr) in curves.items():
        ax.plot(idx, wr, linewidth=1.4, label=name,
                color=STRATEGY_COLORS.get(name, ACCENT))
    ax.axhline(oracle_win_rate, color=TXT, linestyle=":",
               label=f"oracle = {oracle_win_rate:.3f}")
    ax.set_xlabel("Rallies", color=TXT)
    ax.set_ylabel("Cumulative win rate (server)", color=TXT)
    ax.set_title("Win-rate convergence of serve-selection strategies",
                 color=TXT, fontsize=13, fontweight="bold", pad=12)
    leg = ax.legend(facecolor=BG, edgecolor=LINE, labelcolor=TXT)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=C.ANIM_FIG_DPI, facecolor=BG)
    plt.close(fig)


def plot_regret_curves(curves, out_path, title):
    """Cumulative regret (log x-axis) for all strategies."""
    fig = plt.figure(figsize=(10, 6), dpi=C.ANIM_FIG_DPI)
    fig.patch.set_facecolor(BG)
    ax = fig.add_subplot(111)
    ax.set_facecolor(BG)
    for name, (idx, regret) in curves.items():
        ax.plot(idx, regret, linewidth=1.4, label=name,
                color=STRATEGY_COLORS.get(name, ACCENT))
    ax.set_xscale("log")
    ax.set_xlabel("Rallies (log scale)", color=TXT)
    ax.set_ylabel("Cumulative regret", color=TXT)
    ax.set_title(title, color=TXT, fontsize=13, fontweight="bold", pad=12)
    leg = ax.legend(facecolor=BG, edgecolor=LINE, labelcolor=TXT)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=C.ANIM_FIG_DPI, facecolor=BG)
    plt.close(fig)


def plot_arm_shares(shares, arm_means, out_path):
    """Share of pulls per arm, grouped by strategy."""
    names = list(shares.keys())
    n_arms = len(next(iter(shares.values())))
    x = np.arange(n_arms)
    width = 0.8 / len(names)

    fig = plt.figure(figsize=(11, 6), dpi=C.ANIM_FIG_DPI)
    fig.patch.set_facecolor(BG)
    ax = fig.add_subplot(111)
    ax.set_facecolor(BG)
    for k, name in enumerate(names):
        ax.bar(x + k * width, shares[name], width=width, label=name,
               color=STRATEGY_COLORS.get(name, ACCENT))

    ax.set_xticks(x + width * (len(names) - 1) / 2)
    ax.set_xticklabels([f"{C.serve_name(i)}\n(μ={arm_means[i]:.3f})"
                        for i in range(n_arms)], fontsize=8, color=TXT)
    ax.set_xlabel("Serve type (true win prob.)", color=TXT)
    ax.set_ylabel("Share of serves", color=TXT)
    ax.set_title("Serve-selection share by strategy", color=TXT,
                 fontsize=13, fontweight="bold", pad=12)
    leg = ax.legend(facecolor=BG, edgecolor=LINE, labelcolor=TXT)
    _style(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=C.ANIM_FIG_DPI, facecolor=BG)
    plt.close(fig)
