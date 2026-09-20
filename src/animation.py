"""Cinematic animation of the serve-selection study.

Two renderers share one dark, film-like visual language (Locomotive-style):
near-black background, glowing accents, bold titles, generous spacing.

* :func:`animate_rally` - replays a **recorded** episode of a real run.  The
  trajectory is derived from the serve type actually chosen by the strategy,
  the outcome shown is the outcome the simulator produced.  Nothing is
  re-randomised here: the animation is a replay, not a new experiment.
* :func:`animate_learning` - the "training film": per-arm estimates, UCB
  bounds, Beta posteriors, pull shares, running win rate and cumulative
  regret, animated over the checkpoints the study already saves.

Both save to GIF through PillowWriter when ffmpeg is unavailable (the
documented environment has none), and upgrade to mp4 automatically when a
writer appears.
"""
import math

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

from . import config as C

# --------------------------------------------------------------------- style
BG = "#0b0e14"          # near-black canvas
TABLE = "#0f2f22"        # deep green felt
TABLE_EDGE = "#2e4f43"
LINE = "#3a4a5f"         # dark slate grid
ACCENT = "#ffd400"       # glowing gold - the ball
GLOW = "#ffe066"
TRAJ = "#ffb454"
NET = "#cdd9e5"
TXT = "#e6edf3"
MUTED = "#8b98a5"
SERVE_COLORS = ["#4cc2ff", "#ff7b72", "#d2a8ff", "#7ee787", "#ffa657", "#a5d6ff"]

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "savefig.facecolor": BG,
    "text.color": TXT,
    "axes.edgecolor": LINE,
    "axes.labelcolor": TXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "font.family": "DejaVu Sans",
})


# --------------------------------------------------------------- physics map
# Per-serve flight parameters, derived from the spin taxonomy in config.
#   arc1    - apex of the first hop, on the server's own side (m)
#   arc2    - apex of the flight over the net (m); must clear NET_HEIGHT
#   curve   - lateral deviation (m, sign gives the direction)
#   landing - where the serve lands *past the net* (m, always > 0)
#   kick    - height of the little hop after the bounce (m)
SERVE_PHYSICS = {
    0: {"arc1": 0.28, "arc2": 0.26, "curve": +0.00, "landing": 0.95, "kick": +0.09},  # Topspin
    1: {"arc1": 0.26, "arc2": 0.30, "curve": +0.00, "landing": 0.98, "kick": -0.04},  # Backspin
    2: {"arc1": 0.24, "arc2": 0.24, "curve": +0.22, "landing": 0.85, "kick": +0.03},  # Side-spin
    3: {"arc1": 0.15, "arc2": 0.20, "curve": +0.00, "landing": 0.30, "kick": +0.02},  # Short push
    4: {"arc1": 0.12, "arc2": 0.19, "curve": +0.00, "landing": 1.20, "kick": +0.05},  # Long fast
    5: {"arc1": 0.20, "arc2": 0.22, "curve": +0.00, "landing": 0.75, "kick": +0.02},  # No-spin
}

BOUNCE1_X = -0.55      # m: where the serve first touches the server's half
HAND = (-1.37, 0.24)   # m: serve struck near the server's end line, 24 cm up
PHASE = (0.42, 0.90)   # share of the flight before / after the serve bounce


def _resolve_writer(out_path, fps):
    """Return (writer, path) - mp4 when possible, GIF otherwise."""
    try:
        import matplotlib.animation as manim
        available = list(manim.writers.list())
    except Exception:
        available = []
    if out_path.endswith(".mp4") and "ffmpeg" in available:
        return manim.writers["ffmpeg"](fps=fps), out_path
    if out_path.endswith(".mp4"):
        try:  # imageio-ffmpeg bundles its own binary
            import imageio_ffmpeg  # noqa: F401
            from matplotlib.animation import FFMpegWriter
            return FFMpegWriter(fps=fps), out_path
        except Exception:
            out_path = out_path[:-4] + ".gif"
    if not out_path.endswith(".gif"):
        out_path += ".gif"
    return PillowWriter(fps=fps), out_path


def _ball_path(arm, n_samples=None):
    """Return (x, y, height) arrays of the ball flight for a serve type.

    The path has three phases: the first hop on the server's own half, the
    flight over the net to the landing point (always past the net), and the
    small hop after the bounce whose size encodes the spin.
    """
    n = n_samples or C.RALLY_PATH_SAMPLES
    p = SERVE_PHYSICS[int(arm) % len(SERVE_PHYSICS)]
    hw = C.TABLE_WIDTH / 2.0
    a_end, b_end = PHASE

    t = np.linspace(0.0, 1.0, n)
    x = np.empty(n)
    height = np.empty(n)

    # phase 1: hand -> first bounce on our own half
    m1 = t <= a_end
    s1 = t[m1] / a_end
    x[m1] = HAND[0] + (BOUNCE1_X - HAND[0]) * s1
    height[m1] = HAND[1] + (4.0 * p["arc1"] - HAND[1]) * s1 * (1.0 - s1) \
        - HAND[1] * s1
    height[m1] = np.maximum(height[m1], 0.0)

    # phase 2: first bounce -> landing past the net
    m2 = (t > a_end) & (t <= b_end)
    s2 = (t[m2] - a_end) / (b_end - a_end)
    x[m2] = BOUNCE1_X + (p["landing"] - BOUNCE1_X) * s2
    height[m2] = 4.0 * p["arc2"] * s2 * (1.0 - s2)

    # phase 3: the hop after the bounce (negative kick = the ball checks up)
    m3 = t > b_end
    s3 = (t[m3] - b_end) / (1.0 - b_end)
    hop = max(0.02, p["arc2"] * 0.25 + p["kick"])
    x[m3] = p["landing"] + 0.30 * s3
    height[m3] = np.maximum(4.0 * hop * s3 * (1.0 - s3), 0.0)

    # lateral drift: only side spin curves, and it curves across the whole flight
    y = p["curve"] * np.sin(np.pi * np.clip((x - HAND[0]) / (x[-1] - HAND[0]), 0, 1))
    y = y + 0.02 * np.sin(2.0 * np.pi * t)
    y = np.clip(y, -hw + 0.08, hw - 0.08)
    return x, y, height


def landing_point(arm):
    """Where the serve touches down on the receiver's half (m past the net)."""
    return float(SERVE_PHYSICS[int(arm) % len(SERVE_PHYSICS)]["landing"])


def net_clearance(arm, n_samples=None):
    """Ball height where it crosses the net (diagnostic for the tests)."""
    x, _, h = _ball_path(arm, n_samples)
    return float(np.interp(0.0, x, h))


# ------------------------------------------------------------------ rally
def animate_rally(episode, out_path, strategy_name="strategy",
                  episode_index=None, title=None, fps=None):
    """Replay one recorded episode.

    ``episode`` is a trace row produced by ``src.simulator.run_strategy``:
    a dict with keys ``arm``, ``profile``, ``p_return``, ``reward``,
    ``win_rate``, ``pseudo_regret``, ``t``.
    """
    fps = fps or C.ANIM_FPS
    arm = int(episode["arm"])
    x, y, height = _ball_path(arm)
    n = len(x)
    frames = min(C.RALLY_FRAMES, max(40, n // 2))

    hl = C.TABLE_LENGTH / 2.0
    hw = C.TABLE_WIDTH / 2.0

    fig = plt.figure(figsize=(9.5, 8.2), dpi=C.ANIM_FIG_DPI)
    gs = fig.add_gridspec(2, 1, height_ratios=[3, 1], hspace=0.30,
                          left=0.07, right=0.97, top=0.90, bottom=0.07)
    ax = fig.add_subplot(gs[0])
    axh = fig.add_subplot(gs[1])

    # ---- top view --------------------------------------------------------
    ax.add_patch(plt.Rectangle((-hl, -hw), C.TABLE_LENGTH, C.TABLE_WIDTH,
                               fill=True, facecolor=TABLE, edgecolor=TABLE_EDGE,
                               linewidth=2.0, alpha=0.95))
    for gx in np.arange(-hl, hl + 1e-9, C.GRID_STEP):
        ax.plot([gx, gx], [-hw, hw], color=LINE, lw=0.4, alpha=0.35)
    for gy in np.arange(-hw, hw + 1e-9, C.GRID_STEP):
        ax.plot([-hl, hl], [gy, gy], color=LINE, lw=0.4, alpha=0.35)
    ax.plot([0, 0], [-hw, hw], color=NET, lw=2.2, alpha=0.9)
    ax.plot([0, 0], [-hw, hw], color=NET, lw=6.0, alpha=0.10)

    ax.plot(-hl - 0.14, 0, marker="o", ms=11, color="#4cc2ff")
    ax.text(-hl - 0.14, -0.30, "server", color="#4cc2ff", ha="center", fontsize=9)
    ax.plot(hl + 0.14, 0, marker="o", ms=11, color="#ff7b72")
    ax.text(hl + 0.14, -0.30, "receiver", color="#ff7b72", ha="center", fontsize=9)

    ax.set_xlim(-hl - 0.5, hl + 0.5)
    ax.set_ylim(-hw - 0.40, hw + 0.55)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)

    head = (title or f"{strategy_name} · serve #{arm + 1} · {C.serve_name(arm)}")
    ax.set_title(head, fontsize=15, fontweight="bold", color=TXT, pad=14)

    planned, = ax.plot(x, y, color=TRAJ, lw=1.0, ls="--", alpha=0.35)
    trail, = ax.plot([], [], color=GLOW, lw=2.2, alpha=0.9)
    ball, = ax.plot([], [], marker="o", ms=11, color=ACCENT,
                    mec="#fff8d0", mew=1.0)
    halo, = ax.plot([], [], marker="o", ms=22, color=ACCENT, alpha=0.18, ls="none")

    # ---- height profile ---------------------------------------------------
    axh.set_xlim(-hl - 0.15, hl + 0.15)
    axh.set_ylim(-0.02, 0.40)
    axh.set_xlabel("x along the table (m)", fontsize=9)
    axh.set_ylabel("height (m)", fontsize=9)
    axh.grid(alpha=0.18, color=LINE)
    axh.plot(x, height, color=MUTED, lw=0.9, ls=":")
    h_line, = axh.plot([], [], color="#ff7b72", lw=2.0)
    h_dot, = axh.plot([], [], marker="o", color="#ff7b72", ms=5)

    info = (f"P(return) = {episode['p_return']:.2f}   ·   "
            f"receiver profile #{episode['profile'] + 1}   ·   "
            f"rally #{episode['t']}")
    axh.set_title(info, fontsize=9.5, color=MUTED, pad=6)

    result_txt = ax.text(0.0, hw + 0.38, "", ha="center", fontsize=13,
                         fontweight="bold")
    result_txt.set_alpha(0.0)
    if episode["reward"] == 1:
        result_txt.set_text("POINT: SERVER")
        result_txt.set_color("#7ee787")
    else:
        result_txt.set_text("POINT: RECEIVER")
        result_txt.set_color("#ff7b72")
    reg_txt = ax.text(0.0, -hw - 0.28,
                      f"cumulative win rate {episode['win_rate']:.4f} · "
                      f"pseudo-regret {episode['pseudo_regret']:.1f}",
                      ha="center", fontsize=9, color=MUTED)
    reg_txt.set_alpha(0.85)

    step = max(1, n // frames)
    frame_idx = np.arange(0, n, step)
    if frame_idx[-1] != n - 1:
        frame_idx = np.append(frame_idx, n - 1)

    def init():
        trail.set_data([], [])
        ball.set_data([], [])
        halo.set_data([], [])
        h_line.set_data([], [])
        h_dot.set_data([], [])
        return trail, ball, halo, h_line, h_dot

    def update(frame):
        k = frame_idx[frame]
        trail.set_data(x[:k + 1], y[:k + 1])
        ball.set_data([x[k]], [y[k]])
        halo.set_data([x[k]], [y[k]])
        ball.set_markersize(9 + 10 * (height[k] / 0.40))
        h_line.set_data(x[:k + 1], height[:k + 1])
        h_dot.set_data([x[k]], [height[k]])
        if frame >= int(len(frame_idx) * 0.72):
            result_txt.set_alpha(1.0)
        return trail, ball, halo, h_line, h_dot

    anim = FuncAnimation(fig, update, frames=len(frame_idx),
                         init_func=init, interval=1000 // fps, blit=True)
    writer, path = _resolve_writer(out_path, fps)
    anim.save(path, writer=writer)
    plt.close(fig)
    return path


# --------------------------------------------------------------- learning
def animate_learning(history, out_path, strategy_name="strategy",
                     mu=None, mu_star=None, fps=None):
    """Animate the learning process over the checkpoint snapshots."""
    fps = fps or C.ANIM_FPS
    if not history:
        raise ValueError("empty history")
    n_arms = len(history[0]["counts"])
    frames_total = min(C.LEARNING_FRAMES, len(history))
    idxs = np.unique(np.geomspace(1, len(history), frames_total).astype(int)) - 1
    idxs = np.unique(np.clip(idxs, 0, len(history) - 1))
    frames = len(idxs)

    ts = [history[i]["t"] for i in idxs]
    xlabels = [f"{t:,}" for t in ts]

    fig = plt.figure(figsize=(11.5, 7.6), dpi=C.ANIM_FIG_DPI)
    gs = fig.add_gridspec(3, 2, height_ratios=[2, 2, 1.4], width_ratios=[3, 2],
                          hspace=0.55, wspace=0.28,
                          left=0.07, right=0.97, top=0.90, bottom=0.09)

    ax_m = fig.add_subplot(gs[0, 0])   # estimates + UCB bounds
    ax_p = fig.add_subplot(gs[1, 0])   # pull share
    ax_w = fig.add_subplot(gs[2, 0])   # win rate
    ax_b = fig.add_subplot(gs[1, 1])   # Beta posteriors (thompson) / means
    ax_r = fig.add_subplot(gs[2, 1])   # cumulative regret

    for a in (ax_m, ax_p, ax_w, ax_b, ax_r):
        a.set_facecolor(BG)

    xs = np.arange(n_arms)
    width = 0.8 / n_arms
    x0 = max(1.0, float(ts[0]))       # log axes must start above zero

    # estimates + bounds
    means_lines = [ax_m.plot([], [], lw=1.6, color=SERVE_COLORS[a])[0]
                   for a in range(n_arms)]
    bound_lines = [ax_m.plot([], [], lw=1.6, color=SERVE_COLORS[a],
                             alpha=0.35, ls="--")[0] for a in range(n_arms)]
    ax_m.set_xlim(x0, ts[-1])
    ax_m.set_xscale("log")
    ax_m.set_ylim(0.0, 1.0)
    ax_m.set_title("per-serve estimate ± UCB bound", fontsize=10, color=TXT)
    ax_m.set_xlabel("rallies (log)", fontsize=8)
    ax_m.set_ylabel("win probability", fontsize=8)
    ax_m.grid(alpha=0.18, color=LINE)
    if mu is not None:
        for a in range(n_arms):
            ax_m.axhline(mu[a], color=SERVE_COLORS[a], lw=0.5, alpha=0.25)
    if mu_star is not None:
        ax_m.axhline(mu_star, color=TXT, lw=1.0, ls=":", alpha=0.6)
        ax_m.text(ts[0], mu_star, f" oracle {mu_star:.3f}", fontsize=7,
                  color=TXT, va="bottom", alpha=0.8)

    # pull share bars
    share_bars = [ax_p.bar([xs[a]], [0.0], width=width, color=SERVE_COLORS[a])[0]
                  for a in range(n_arms)]
    ax_p.set_xlim(-0.5, n_arms - 0.2)
    ax_p.set_ylim(0, 1)
    ax_p.set_xticks(xs)
    ax_p.set_xticklabels([C.serve_name(a) for a in range(n_arms)],
                         fontsize=7, rotation=20)
    ax_p.set_title("share of serves played", fontsize=10, color=TXT)
    ax_p.set_ylabel("share", fontsize=8)
    ax_p.grid(alpha=0.18, color=LINE, axis="y")

    # win rate
    win_line, = ax_w.plot([], [], color=ACCENT, lw=2.0)
    if mu_star is not None:
        ax_w.axhline(mu_star, color=TXT, lw=1.0, ls=":", alpha=0.6)
    ax_w.set_xlim(x0, ts[-1])
    ax_w.set_xscale("log")
    ax_w.set_ylim(0.0, 0.65)
    ax_w.set_title("running win rate vs oracle", fontsize=10, color=TXT)
    ax_w.set_xlabel("rallies (log)", fontsize=8)
    ax_w.set_ylabel("win rate", fontsize=8)
    ax_w.grid(alpha=0.18, color=LINE)

    # regret
    reg_line, = ax_r.plot([], [], color="#ff7b72", lw=2.0)
    ax_r.set_xlim(x0, ts[-1])
    ax_r.set_xscale("log")
    y_max = max(h["pseudo_regret"] for h in history) * 1.05 + 1.0
    ax_r.set_ylim(0, y_max)
    ax_r.set_title("cumulative pseudo-regret", fontsize=10, color=TXT)
    ax_r.set_xlabel("rallies (log)", fontsize=8)
    ax_r.set_ylabel("regret", fontsize=8)
    ax_r.grid(alpha=0.18, color=LINE)

    # posterior / means panel
    post_lines = []
    for a in range(n_arms):
        line, = ax_b.plot([], [], lw=1.4, color=SERVE_COLORS[a])
        post_lines.append(line)
    ax_b.set_xlim(0.0, 1.0)
    ax_b.set_ylim(0.0, C.BETA_PANEL_YMAX)
    ax_b.set_title("serve belief (Beta posterior / mean)", fontsize=10, color=TXT)
    ax_b.set_xlabel("win probability", fontsize=8)
    ax_b.set_ylabel("density", fontsize=8)
    ax_b.grid(alpha=0.18, color=LINE)

    t_txt = fig.text(0.5, 0.955, "", ha="center", fontsize=13,
                     fontweight="bold", color=TXT)
    t_txt.set_text(f"{strategy_name} · learning film")

    def _beta_pdf(xs, a, b):
        # Computed in log space: the normaliser overflows for large alpha+beta
        # (a Thompson posterior is a very sharp spike after a few thousand pulls).
        if a <= 0 or b <= 0:
            return np.zeros_like(xs)
        log_norm = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        log_pdf = log_norm + (a - 1.0) * np.log(xs) + (b - 1.0) * np.log1p(-xs)
        with np.errstate(over="ignore", invalid="ignore"):
            return np.exp(log_pdf)

    def init():
        for ln in means_lines + bound_lines + post_lines:
            ln.set_data([], [])
        win_line.set_data([], [])
        reg_line.set_data([], [])
        for b in share_bars:
            b.set_height(0)
        return []

    def update(frame):
        h = history[idxs[frame]]
        t_now = h["t"]
        c = C.UCB_C
        for a in range(n_arms):
            n_a = h["counts"][a]
            m = h["means"][a]
            means_lines[a].set_data(ts[:frame + 1],
                                    [history[idxs[k]]["means"][a]
                                     for k in range(frame + 1)])
            bounds = []
            for k in range(frame + 1):
                snap = history[idxs[k]]
                nk = snap["counts"][a]
                mk = snap["means"][a]
                if nk > 0 and mk == mk:      # mk == mk filters NaN
                    bounds.append(min(1.0, mk + c * math.sqrt(
                        math.log(max(snap["t"], 2)) / nk)))
                else:
                    bounds.append(float("nan"))
            bound_lines[a].set_data(ts[:frame + 1], bounds)
            share_bars[a].set_height(n_a / max(t_now, 1))
            if "alpha" in h and m == m:
                al = max(h["alpha"][a], 1.0)
                be = max(h["beta"][a], 1.0)
                grid = np.linspace(0.001, 0.999, 120)
                pdf = _beta_pdf(grid, al, be)
                post_lines[a].set_data(grid, np.minimum(pdf, C.BETA_PANEL_YMAX))
            elif m == m:
                post_lines[a].set_data([m, m], [0, C.BETA_PANEL_YMAX * 0.6])
            else:
                post_lines[a].set_data([], [])
        win_line.set_data(ts[:frame + 1],
                          [history[idxs[k]]["win_rate"] for k in range(frame + 1)])
        reg_line.set_data(ts[:frame + 1],
                          [history[idxs[k]]["pseudo_regret"] for k in range(frame + 1)])
        t_txt.set_text(f"{strategy_name} · learning film · rally {t_now:,}")
        return []

    anim = FuncAnimation(fig, update, frames=frames,
                         init_func=init, interval=1000 // fps, blit=False)
    writer, path = _resolve_writer(out_path, fps)
    anim.save(path, writer=writer)
    plt.close(fig)
    return path
