"""Render one real recorded game as an MP4 video and build the popup player page.

    python render_match_video.py
    python render_match_video.py --strategy thompson --seed 42 --fps 30

What it does
------------
1. Plays one real game (game to 11, serve rotation every 2 points, deuce every
   point) with a bandit strategy against a uniform opponent and records every
   point - the same rules code as ``src.match``, so the video shows the study's
   own match logic, not a re-implementation.
2. Draws every frame itself with Pillow (fast, no matplotlib overhead) in the
   project's dark cinematic style and encodes an H.264 MP4 through the ffmpeg
   binary bundled with ``imageio-ffmpeg`` - no system ffmpeg required.
3. Writes ``results/match_viewer.html``: a self-contained page whose button
   opens the video in a popup window (modal) and can also spawn a real browser
   popup window.

Outputs
-------
    results/match_video.mp4      the match video (H.264, yuv420p, faststart)
    results/match_poster.jpg     a representative frame for the page hero
    results/match_data.json      the recorded point log
    results/match_viewer.html    the popup player (data inlined, works from file://)
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src import config as C
from src.animation import _ball_path, SERVE_PHYSICS
from src.match import simulate_game
from src.probability_matrix import generate_matrix
from src.strategies import STRATEGY_ORDER, make_strategy, make_rng, strategy_seed

# ------------------------------------------------------------------ canvas
W, H = 1280, 720
FPS_DEFAULT = 30
BG = (11, 14, 20)
PANEL = (17, 21, 29)
LINE = (35, 42, 54)
TXT = (230, 237, 243)
MUTED = (139, 152, 165)
ACCENT = (255, 212, 0)
GLOW = (255, 224, 102)
FELT = (15, 47, 34)
FELT_EDGE = (46, 79, 67)
NET = (205, 217, 229)
BLUE = (76, 194, 255)
RED = (255, 123, 114)
GREEN = (126, 231, 135)

SCALE = 320.0                       # pixels per metre
TABLE_PX_W = C.TABLE_LENGTH * SCALE
TABLE_PX_H = C.TABLE_WIDTH * SCALE
TABLE_L = int((W - TABLE_PX_W) / 2)
TABLE_T = 140
HUD_H = 96
BAR_T = HUD_H + TABLE_PX_H + 34

FLIGHT_FRAMES = 60                  # per point
HOLD_FRAMES = 16                    # freeze on the point result
INTRO_FRAMES = 45
OUTRO_FRAMES = 75

_FONT_DIR = None


def _font(size, bold=False):
    global _FONT_DIR
    if _FONT_DIR is None:
        import matplotlib
        _FONT_DIR = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(os.path.join(_FONT_DIR, name), size)


def _m2px(x, y):
    """Metres (table centre = origin) -> canvas pixels."""
    px = TABLE_L + (float(x) + C.TABLE_LENGTH / 2.0) * SCALE
    py = TABLE_T + (float(y) + C.TABLE_WIDTH / 2.0) * SCALE
    return px, py


def _base_canvas():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # table
    d.rectangle([TABLE_L, TABLE_T, TABLE_L + TABLE_PX_W, TABLE_T + TABLE_PX_H],
                fill=FELT, outline=FELT_EDGE, width=3)
    for gx in np.arange(-C.TABLE_LENGTH / 2, C.TABLE_LENGTH / 2 + 1e-9, C.GRID_STEP):
        px, _ = _m2px(gx, -C.TABLE_WIDTH / 2)
        d.line([px, TABLE_T, px, TABLE_T + TABLE_PX_H], fill=(28, 58, 45), width=1)
    for gy in np.arange(-C.TABLE_WIDTH / 2, C.TABLE_WIDTH / 2 + 1e-9, C.GRID_STEP):
        _, py = _m2px(-C.TABLE_LENGTH / 2, gy)
        d.line([TABLE_L, py, TABLE_L + TABLE_PX_W, py], fill=(28, 58, 45), width=1)
    # net
    nx, _ = _m2px(0.0, 0.0)
    d.line([nx, TABLE_T, nx, TABLE_T + TABLE_PX_H], fill=NET, width=3)
    # players
    sx, sy = _m2px(-C.TABLE_LENGTH / 2 - 0.16, 0.0)
    rx, ry = _m2px(C.TABLE_LENGTH / 2 + 0.16, 0.0)
    d.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=BLUE)
    d.ellipse([rx - 9, ry - 9, rx + 9, ry + 9], fill=RED)
    d.text((sx, sy + 16), "SERVER", font=_font(13, True), fill=BLUE, anchor="mm")
    d.text((rx, ry + 16), "RECEIVER", font=_font(13, True), fill=RED, anchor="mm")
    return img, d


def _hud(img, d, state):
    """Top scoreboard strip."""
    d.rectangle([0, 0, W, HUD_H - 12], fill=PANEL)
    d.line([0, HUD_H - 12, W, HUD_H - 12], fill=LINE, width=2)

    d.text((36, 24), "MATCH  ·  table tennis", font=_font(15, True), fill=ACCENT)
    d.text((36, 48), f"server strategy: {state['strategy']}", font=_font(20, True), fill=TXT)

    d.text((W // 2, 34), f"{state['score_a']} : {state['score_b']}",
           font=_font(44, True), fill=TXT, anchor="mm")
    d.text((W // 2, 74), f"point {state['point_no']} of {state['points_total']}",
           font=_font(14), fill=MUTED, anchor="mm")

    d.text((W - 36, 46), state["server_label"], font=_font(18, True),
           fill=BLUE if state["server"] == "A" else RED, anchor="rm")

    # point strip: one dot per played point
    x = W - 36
    for p in reversed(state["history"][-22:]):
        col = GREEN if p["a_wins"] else RED
        d.ellipse([x - 7, 70, x - 1, 76], fill=col)
        x -= 11


def _caption(d, text, sub, colour=TXT):
    d.rectangle([0, BAR_T - 12, W, H], fill=PANEL)
    d.line([0, BAR_T - 12, W, BAR_T - 12], fill=LINE, width=2)
    d.text((36, BAR_T + 26), text, font=_font(24, True), fill=colour)
    d.text((36, BAR_T + 58), sub, font=_font(15), fill=MUTED)


def _draw_ball(img, d, path, k, colour=ACCENT):
    x, y, h = path
    px, py = _m2px(x[k], y[k])
    # trail
    if k:
        for j in range(max(0, k - 26), k):
            a = (j - (k - 26)) / 26.0
            col = tuple(int(BG[i] + (colour[i] - BG[i]) * (0.12 + 0.55 * a)) for i in range(3))
            p1 = _m2px(x[j], y[j])
            p2 = _m2px(x[j + 1], y[j + 1])
            d.line([p1[0], p1[1], p2[0], p2[1]], fill=col, width=2 + int(3 * a))
    r = 5.0 + 11.0 * (float(h[k]) / 0.40)
    d.ellipse([px - r * 2.1, py - r * 2.1, px + r * 2.1, py + r * 2.1],
              fill=tuple(int(BG[i] + (colour[i] - BG[i]) * 0.16) for i in range(3)))
    d.ellipse([px - r * 1.4, py - r * 1.4, px + r * 1.4, py + r * 1.4],
              fill=tuple(int(BG[i] + (colour[i] - BG[i]) * 0.35) for i in range(3)))
    d.ellipse([px - r, py - r, px + r, py + r], fill=colour, outline=(255, 248, 208), width=1)


# ------------------------------------------------------------------ frames
def _intro_frames(strategy, seed, opponent):
    for i in range(INTRO_FRAMES):
        img, d = _base_canvas()
        _hud(img, d, {"strategy": strategy, "score_a": 0, "score_b": 0,
                      "point_no": 0, "points_total": "?", "server": "A",
                      "server_label": "", "history": []})
        a = min(1.0, i / 16.0)
        col = tuple(int(BG[j] + (TXT[j] - BG[j]) * a) for j in range(3))
        d.text((W // 2, H // 2 - 40), "MATCH  VIDEO", font=_font(58, True),
               fill=tuple(int(BG[j] + (ACCENT[j] - BG[j]) * a) for j in range(3)), anchor="mm")
        d.text((W // 2, H // 2 + 30),
               f"{strategy} vs {opponent}  ·  game to {C.MATCH_POINTS_TO_WIN}",
               font=_font(22, True), fill=col, anchor="mm")
        d.text((W // 2, H // 2 + 70),
               f"serve rotation every {C.MATCH_SERVE_ROTATION} points, "
               f"every point from {C.MATCH_DEUCE_FROM}-{C.MATCH_DEUCE_FROM}  ·  seed {seed}",
               font=_font(16), fill=MUTED, anchor="mm")
        yield img


def _outro_frames(state):
    for i in range(OUTRO_FRAMES):
        img, d = _base_canvas()
        _hud(img, d, state)
        _caption(d, "FINAL", f"points played: {state['points_total']}")
        a = min(1.0, i / 16.0)
        who = "SERVER WINS" if state["score_a"] > state["score_b"] else "RECEIVER WINS"
        col = GREEN if state["score_a"] > state["score_b"] else RED
        d.text((W // 2, H // 2 - 10), who, font=_font(52, True),
               fill=tuple(int(BG[j] + (col[j] - BG[j]) * a) for j in range(3)), anchor="mm")
        d.text((W // 2, H // 2 + 50), f"{state['score_a']} : {state['score_b']}",
               font=_font(40, True), fill=TXT, anchor="mm")
        yield img


def render(strategy_name, seed, fps, out_dir):
    matrix = generate_matrix(seed=seed,
                             shape=(C.N_SERVE_TYPES, C.N_ANTICIPATION_PROFILES),
                             lo=C.PROB_MIN, hi=C.PROB_MAX)

    strat = make_strategy(strategy_name, make_rng(seed, strategy_name))
    game_rng = random.Random(strategy_seed(seed, strategy_name) + 1013)
    game = simulate_game(strat, matrix, game_rng, record=True)
    log = game["point_log"]
    total = len(log)

    # pre-compute the ball path for every point
    paths = [_ball_path(p["arm"]) for p in log]

    state = {"strategy": strategy_name, "score_a": 0, "score_b": 0,
             "point_no": 0, "points_total": total, "server": "A",
             "server_label": f"serve: {strategy_name}", "history": []}

    frames = list(_intro_frames(strategy_name, seed, "uniform opponent"))

    poster = None
    for idx, point in enumerate(log, start=1):
        x, y, h = paths[idx - 1]
        n = len(x)
        step = max(1, n // FLIGHT_FRAMES)
        kidx = list(range(0, n, step))
        if kidx[-1] != n - 1:
            kidx.append(n - 1)

        serve_name = C.serve_name(point["arm"])
        who = "server (strategy)" if point["server"] == "A" else "server (opponent)"

        state.update({
            "point_no": idx,
            "server": point["server"],
            "server_label": ("serve: strategy" if point["server"] == "A"
                             else "serve: opponent"),
        })

        for k in kidx:
            img, d = _base_canvas()
            _hud(img, d, state)
            _draw_ball(img, d, (x, y, h), k,
                       colour=ACCENT if point["server"] == "A" else (255, 180, 120))
            _caption(d,
                     f"POINT {idx}  ·  {serve_name}",
                     f"P(return) = {point['p_return']:.2f}   ·   "
                     f"receiver profile #{point['profile'] + 1}   ·   {who}")
            frames.append(img)
            if poster is None and k > len(kidx) // 2:
                poster = img.copy()

        # result hold
        state["score_a"] = point["score_a"]
        state["score_b"] = point["score_b"]
        state["history"].append(point)
        for _ in range(HOLD_FRAMES):
            img, d = _base_canvas()
            _hud(img, d, state)
            _draw_ball(img, d, (x, y, h), n - 1,
                       colour=ACCENT if point["server"] == "A" else (255, 180, 120))
            won = point["a_wins"]
            _caption(d,
                     f"POINT {idx}  ·  {'STRATEGY WINS THE POINT' if won else 'OPPONENT WINS THE POINT'}",
                     f"{serve_name}  ·  P(return) = {point['p_return']:.2f}   ·   "
                     f"score {point['score_a']}:{point['score_b']}",
                     colour=GREEN if won else RED)
            frames.append(img)

    frames.extend(_outro_frames(state))

    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, "match_video.mp4")

    import imageio_ffmpeg
    writer = imageio_ffmpeg.write_frames(
        mp4, (W, H), fps=fps, codec="libx264", quality=7,
        pix_fmt_in="rgb24", pix_fmt_out="yuv420p",
        macro_block_size=None, ffmpeg_log_level="error",
        output_params=["-movflags", "+faststart"],
    )
    writer.send(None)
    for img in frames:
        writer.send(img.tobytes())
    writer.close()

    if poster is not None:
        poster.save(os.path.join(out_dir, "match_poster.jpg"), quality=88)

    data = {
        "strategy": strategy_name,
        "opponent": "uniform server, no adaptation",
        "seed": seed,
        "fps": fps,
        "frames": len(frames),
        "duration_s": round(len(frames) / fps, 2),
        "winner": "server" if game["winner"] == "A" else "receiver",
        "score": [game["score_a"], game["score_b"]],
        "points": total,
        "a_serve_win_rate": round(game["a_serve_win_rate"], 4),
        "point_log": log,
    }
    with open(os.path.join(out_dir, "match_data.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)

    return mp4, data


# ------------------------------------------------------------------- page
def build_viewer(out_dir, data):
    payload = json.dumps(data, ensure_ascii=False)
    rows = "\n".join(
        f'<tr><td>{p["n"]}</td>'
        f'<td>{"you" if p["server"] == "A" else "opponent"}</td>'
        f'<td>{C.serve_name(p["arm"])}</td>'
        f'<td>{p["p_return"]:.2f}</td>'
        f'<td class="{ "win" if p["a_wins"] else "loss" }">'
        f'{"you" if p["a_wins"] else "opponent"}</td>'
        f'<td>{p["score_a"]}:{p["score_b"]}</td></tr>'
        for p in data["point_log"]
    )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Матч — видео · pingpong_simulation</title>
<style>
  :root{{--bg:#0b0e14;--panel:#11151d;--line:#232a36;--txt:#e6edf3;--muted:#8b98a5;
         --accent:#ffd400;--glow:#ffe066;--ok:#7ee787;--bad:#ff7b72}}
  *{{box-sizing:border-box}}
  body{{margin:0;background:var(--bg);color:var(--txt);
        font:16px/1.6 "Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:1120px;margin:0 auto;padding:48px 24px 88px}}
  .kicker{{color:var(--accent);letter-spacing:.18em;text-transform:uppercase;font-size:12px;font-weight:800}}
  h1{{font-size:clamp(28px,4.4vw,46px);margin:12px 0 8px;font-weight:800;line-height:1.1}}
  h1 span{{color:var(--glow)}}
  p.lede{{color:var(--muted);max-width:70ch}}
  .hero{{position:relative;margin:28px 0 8px;border:1px solid var(--line);border-radius:14px;
         overflow:hidden;background:#000}}
  .hero img{{display:block;width:100%;opacity:.85}}
  .hero .play{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}}
  .btn{{appearance:none;border:0;cursor:pointer;font:inherit;font-weight:750;
        padding:14px 26px;border-radius:999px;background:var(--accent);color:#141414;
        box-shadow:0 0 40px rgba(255,212,0,.35);transition:transform .15s ease,box-shadow .15s ease}}
  .btn:hover{{transform:translateY(-2px);box-shadow:0 0 60px rgba(255,212,0,.5)}}
  .btn.ghost{{background:transparent;color:var(--txt);border:1px solid var(--line);box-shadow:none}}
  .row{{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0 6px}}
  .stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin:26px 0}}
  .card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px}}
  .card b{{display:block;font-size:26px;color:var(--glow)}}
  .card small{{color:var(--muted)}}
  table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:14.5px}}
  th,td{{border:1px solid var(--line);padding:8px 10px;text-align:left}}
  th{{background:#151b25;color:var(--glow)}}
  .win{{color:var(--ok);font-weight:700}} .loss{{color:var(--bad);font-weight:700}}
  .modal{{position:fixed;inset:0;background:rgba(4,6,10,.92);display:none;
          align-items:center;justify-content:center;z-index:50;padding:20px}}
  .modal.open{{display:flex}}
  .modal .box{{width:min(1180px,96vw);background:#000;border:1px solid var(--line);
               border-radius:14px;overflow:hidden;box-shadow:0 30px 90px rgba(0,0,0,.7)}}
  .modal video{{display:block;width:100%;height:auto;background:#000}}
  .modal .bar{{display:flex;justify-content:space-between;align-items:center;
               padding:10px 14px;background:var(--panel)}}
  .x{{cursor:pointer;background:transparent;border:1px solid var(--line);color:var(--txt);
      border-radius:8px;padding:6px 12px;font:inherit}}
  footer{{margin-top:56px;color:var(--muted);font-size:13.5px;border-top:1px solid var(--line);padding-top:18px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">Видео матча</div>
  <h1>Одна настоящая партия,<br><span>отрисованная по записанным событиям</span></h1>
  <p class="lede">Партия до 11 очков по правилам настольного тенниса: подача меняется каждые
    два очка, при 10-10 — каждое очко. Подачу на своих очках выбирает стратегия
    <b>{data['strategy']}</b>; соперник подаёт равномерно. Траектория мяча зависит от типа
    подачи, счёт и результат очка взяты из самой симуляции.</p>

  <div class="hero">
    <img src="match_poster.jpg" alt="кадр матча">
    <div class="play"><button class="btn" id="open">▶ Смотреть матч</button></div>
  </div>

  <div class="row">
    <button class="btn ghost" id="popup">Открыть в отдельном окне</button>
    <a class="btn ghost" href="match_video.mp4" download>Скачать MP4</a>
  </div>

  <div class="stats">
    <div class="card"><b>{data['score'][0]} : {data['score'][1]}</b><small>итоговый счёт</small></div>
    <div class="card"><b>{data['duration_s']:.0f} с</b><small>длительность видео, {data['fps']} fps</small></div>
    <div class="card"><b>{data['points']}</b><small>разыгранных очков</small></div>
    <div class="card"><b>{data['a_serve_win_rate']*100:.0f}%</b><small>очков выиграно на своей подаче</small></div>
  </div>

  <h2 style="margin-top:36px">Разбор по очкам</h2>
  <table>
    <tr><th>Очко</th><th>Подаёт</th><th>Тип подачи</th><th>P(приёма)</th><th>Очко за</th><th>Счёт</th></tr>
    {rows}
  </table>

  <footer>Страница самодостаточна: видео лежит рядом файлом, интернет не нужен.
    Открыть её можно локально, а плеер — во всплывающем окне кнопкой выше.</footer>
</div>

<div class="modal" id="modal">
  <div class="box">
    <video id="video" controls playsinline preload="metadata" poster="match_poster.jpg">
      <source src="match_video.mp4" type="video/mp4">
      Ваш браузер не поддерживает видео HTML5.
    </video>
    <div class="bar">
      <span style="color:var(--muted);font-size:13.5px">
        {data['strategy']} · seed {data['seed']} · {data['fps']} fps · {data['frames']} кадров</span>
      <button class="x" id="close">Закрыть (Esc)</button>
    </div>
  </div>
</div>

<script>
  const DATA = {payload};
  const modal = document.getElementById('modal');
  const video = document.getElementById('video');

  function open(){{
    modal.classList.add('open');
    if (video.paused) {{ video.currentTime = 0; video.play().catch(()=>{{}}); }}
  }}
  function close(){{
    modal.classList.remove('open');
    video.pause();
  }}
  document.getElementById('open').addEventListener('click', open);
  document.getElementById('close').addEventListener('click', close);
  modal.addEventListener('click', e => {{ if (e.target === modal) close(); }});
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') close(); }});

  document.getElementById('popup').addEventListener('click', () => {{
    window.open(location.pathname + '?popup=1', 'match_popup',
                'width=1240,height=800,menubar=no,toolbar=no');
  }});

  if (new URLSearchParams(location.search).get('popup') === '1') {{
    document.querySelector('.wrap').style.display = 'none';
    document.body.style.background = '#000';
    open();
  }}
</script>
</body>
</html>
"""
    path = os.path.join(out_dir, "match_viewer.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strategy", choices=list(STRATEGY_ORDER), default="thompson")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--fps", type=int, default=FPS_DEFAULT)
    ap.add_argument("--out-dir", default=C.RESULTS_DIR)
    args = ap.parse_args(argv)

    out_dir = args.out_dir
    mp4, data = render(args.strategy, args.seed, args.fps, out_dir)
    page = build_viewer(out_dir, data)

    size_mb = os.path.getsize(mp4) / 1024 / 1024
    print(f"strategy     : {args.strategy}")
    print(f"result       : {data['score'][0]}:{data['score'][1]} "
          f"({data['points']} points, winner: {data['winner']})")
    print(f"video        : {mp4}  {data['duration_s']}s  {size_mb:.1f} MB")
    print(f"player page  : {page}")
    return mp4


if __name__ == "__main__":
    main()
