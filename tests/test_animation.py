"""Tests for the animation module: serve physics, writer selection, smoke render."""
import os

import numpy as np
import pytest

from src import config as C
from src.animation import (_ball_path, net_clearance, landing_point,
                           _resolve_writer, SERVE_PHYSICS, animate_rally,
                           animate_learning)


@pytest.fixture(autouse=True)
def _fast_frames(monkeypatch):
    """Keep the render smoke tests quick without changing the shipped defaults."""
    monkeypatch.setattr(C, "RALLY_FRAMES", 16)
    monkeypatch.setattr(C, "LEARNING_FRAMES", 12)


def test_every_serve_lands_past_the_net():
    for arm in range(6):
        assert landing_point(arm) > 0.15, f"serve {arm} lands behind the net"
        x, _, _ = _ball_path(arm)
        assert x[-1] >= landing_point(arm) - 1e-9


def test_every_serve_clears_the_net():
    for arm in range(6):
        assert net_clearance(arm) > C.NET_HEIGHT, \
            f"serve {arm} hits the net: {net_clearance(arm):.3f} m"


def test_serve_types_are_visually_distinct():
    landings = [landing_point(a) for a in range(6)]
    apexes = [round(float(_ball_path(a)[2].max()), 3) for a in range(6)]
    assert len(set(landings)) == 6, landings
    assert len(set(apexes)) == 6, apexes


def test_side_spin_curves_and_others_do_not():
    lateral = [float(np.max(np.abs(_ball_path(a)[1]))) for a in range(6)]
    assert lateral[2] > 5 * max(lateral[:2] + lateral[3:]), lateral


def test_short_serve_lands_close_to_the_net():
    short_x = landing_point(3)
    long_x = landing_point(4)
    assert short_x < long_x
    assert short_x < 0.5          # a short serve lands just past the net
    assert long_x > 1.0           # a long fast serve lands deep


def test_ball_height_never_negative():
    for arm in range(6):
        _, _, h = _ball_path(arm)
        assert np.all(h >= -1e-9)


def test_writer_prefers_mp4_when_an_encoder_exists(tmp_path):
    """The writer contract: mp4 when an encoder is reachable, GIF otherwise.

    The environment may or may not carry an encoder (system ffmpeg or the
    bundled binary inside ``imageio-ffmpeg``), so the test asserts the
    contract rather than one specific outcome.
    """
    import importlib.util
    import matplotlib.animation as manim

    has_encoder = ("ffmpeg" in manim.writers.list()
                   or importlib.util.find_spec("imageio_ffmpeg") is not None)
    writer, path = _resolve_writer(str(tmp_path / "x.mp4"), 25)
    if has_encoder:
        assert path.endswith(".mp4")
    else:
        assert path.endswith(".gif"), "without an encoder we must fall back to GIF"


def test_writer_gif_passthrough(tmp_path):
    out = str(tmp_path / "x.gif")
    writer, path = _resolve_writer(out, 25)
    assert path == out


def test_animate_rally_renders(tmp_path):
    episode = {"t": 1, "arm": 4, "profile": 2, "p_return": 0.31,
               "reward": 1, "win_rate": 0.5, "pseudo_regret": 12.0}
    out = str(tmp_path / "rally.gif")
    path = animate_rally(episode, out, strategy_name="ucb1", episode_index=1)
    assert os.path.exists(path)
    assert os.path.getsize(path) > 10_000


def test_animate_learning_renders(tmp_path):
    history = []
    counts = [0] * 6
    for t in range(1, 41):
        counts[(t % 6)] += 1
        counts[4] += 1
        history.append({
            "t": t * 100,
            "win_rate": 0.5 + 0.001 * t,
            "pseudo_regret": 100.0 / t,
            "realized_regret": 120.0 / t,
            "counts": list(counts),
            "means": [0.4] * 6,
        })
    out = str(tmp_path / "learning.gif")
    path = animate_learning(history, out, strategy_name="uniform")
    assert os.path.exists(path)
    assert os.path.getsize(path) > 10_000


def test_animate_learning_with_posteriors(tmp_path):
    history = []
    for t in range(1, 21):
        history.append({
            "t": t * 100,
            "win_rate": 0.5,
            "pseudo_regret": 50.0 / t,
            "realized_regret": 60.0 / t,
            "counts": [t] * 6,
            "means": [0.4, 0.45, 0.5, 0.35, 0.55, 0.42],
            "alpha": [1.0 + t, 1.0 + t, 1.0 + t, 1.0 + t, 1.0 + t, 1.0 + t],
            "beta": [1.0 + t] * 6,
        })
    out = str(tmp_path / "learning_beta.gif")
    path = animate_learning(history, out, strategy_name="thompson")
    assert os.path.exists(path)
    assert os.path.getsize(path) > 10_000
