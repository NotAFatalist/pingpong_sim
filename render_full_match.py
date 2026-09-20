"""Render a complete match to video with multi-stroke rallies and FUI overlays.

    python render_full_match.py --strategy thompson --difficulty hard --best-of 3
    python render_full_match.py --no-clips --no-overlays

What it produces
----------------
``results/full_match.mp4``      the whole match on one timeline (all games)
``results/rally_index.json``    every rally with its timecodes and numbers
``results/full_match_meta.json`` match summary and overlay statistics
``results/clips/*.mp4``         per-rally clips for the long rallies

The video carries a compact FUI HUD (score, stroke counter, rally length,
timeline with long-rally marks).  The rich data layer lives in the match centre
page, which reads this index and can be toggled by the viewer - so the overlays
stay in sync with the footage without being baked in.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src import config as C
from src import media
from src.ai import DIFFICULTIES
from src.matchplay import play_match
from src.rally import stroke_trajectory
from src.rules import RULES

# ------------------------------------------------------------------ canvas
W, H = 1280, 720
BG = (9, 11, 16)
PANEL = (14, 19, 27)
PANEL_EDGE = (44, 78, 96)
GRID_LINE = (26, 40, 52)
TXT = (230, 237, 243)
MUTED = (130, 148, 166)
CYAN = (78, 208, 226)
AMBER = (255, 196, 84)
GREEN = (126, 231, 135)
RED = (255, 118, 112)
FELT = (13, 42, 33)
FELT_EDGE = (40, 92, 74)
NET = (206, 220, 232)

SCALE = 280.0                     # px per metre; keeps the table clear of the HUD panels
TABLE_L = 302
TABLE_T = 138
TABLE_W_PX = C.TABLE_LENGTH * SCALE
TABLE_H_PX = C.TABLE_WIDTH * SCALE

FLIGHT_FRAMES = 10         # frames per stroke (smoother ball motion)
SERVE_CARD_FRAMES = 6
RESULT_FRAMES = 12
GAME_CARD_FRAMES = 22
INTRO_FRAMES = 45
OUTRO_FRAMES = 60

_FONTS = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        import matplotlib
        d = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        _FONTS[key] = ImageFont.truetype(os.path.join(d, name), size)
    return _FONTS[key]


def m2px(x, y):
    return (TABLE_L + (float(x) + C.TABLE_LENGTH / 2) * SCALE,
            TABLE_T + (float(y) + C.TABLE_WIDTH / 2) * SCALE)


def panel(d, box, title=None, accent=CYAN):
    """Holographic panel: thin bright frame, faint fill, corner brackets."""
    x0, y0, x1, y1 = box
    d.rectangle([x0, y0, x1, y1], fill=PANEL, outline=PANEL_EDGE, width=1)
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1),
                             (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([cx, cy, cx + dx * 14, cy], fill=accent, width=2)
        d.line([cx, cy, cx, cy + dy * 14], fill=accent, width=2)
    if title:
        d.text((x0 + 10, y0 + 8), title, font=font(12, True), fill=accent)


def base_frame():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # faint scanning grid (FUI backdrop)
    for gx in range(0, W, 40):
        d.line([gx, 0, gx, H], fill=(16, 22, 30), width=1)
    for gy in range(0, H, 40):
        d.line([0, gy, W, gy], fill=(16, 22, 30), width=1)
    # table
    d.rectangle([TABLE_L, TABLE_T, TABLE_L + TABLE_W_PX, TABLE_T + TABLE_H_PX],
                fill=FELT, outline=FELT_EDGE, width=2)
    for gx in np.arange(-C.TABLE_LENGTH / 2, C.TABLE_LENGTH / 2 + 1e-9, C.GRID_STEP):
        px, _ = m2px(gx, 0)
        d.line([px, TABLE_T, px, TABLE_T + TABLE_H_PX], fill=GRID_LINE, width=1)
    for gy in np.arange(-C.TABLE_WIDTH / 2, C.TABLE_WIDTH / 2 + 1e-9, C.GRID_STEP):
        _, py = m2px(0, gy)
        d.line([TABLE_L, py, TABLE_L + TABLE_W_PX, py], fill=GRID_LINE, width=1)
    nx, _ = m2px(0, 0)
    d.line([nx, TABLE_T, nx, TABLE_T + TABLE_H_PX], fill=NET, width=3)
    return img, d


def draw_players(d, active_side=None, active_pos=None):
    """Draw both players; the active one stands where the ball is."""
    for side, x, colour, label in (("A", -C.TABLE_LENGTH / 2 - 0.18, CYAN, "A · strategy"),
                                   ("B", C.TABLE_LENGTH / 2 + 0.18, RED, "B · opponent")):
        if side == active_side and active_pos is not None:
            px, py = m2px(active_pos[0], active_pos[1])
        else:
            px, py = m2px(x, 0)
        r = 10 if side == active_side else 7
        d.ellipse([px - r, py - r, px + r, py + r], fill=colour)
        d.text((px, py + 18), label, font=font(11, True), fill=colour, anchor="mm")


def draw_ball(img, d, path, k, colour):
    x, y, h = path
    px, py = m2px(x[k], y[k])
    if k:
        for j in range(max(0, k - 18), k):
            a = (j - (k - 18)) / 18.0
            col = tuple(int(BG[i] + (colour[i] - BG[i]) * (0.15 + 0.6 * a)) for i in range(3))
            p1, p2 = m2px(x[j], y[j]), m2px(x[j + 1], y[j + 1])
            d.line([p1[0], p1[1], p2[0], p2[1]], fill=col, width=1 + int(3 * a))
    r = 4.0 + 7.0 * (float(h[k]) / 0.35)
    d.ellipse([px - r * 2.2, py - r * 2.2, px + r * 2.2, py + r * 2.2],
              fill=tuple(int(BG[i] + (colour[i] - BG[i]) * 0.18) for i in range(3)))
    d.ellipse([px - r, py - r, px + r, py + r], fill=colour, outline=(255, 252, 225), width=1)


def hud(img, d, ctx):
    """Compact FUI HUD baked into the video."""
    # left: match state
    panel(d, (18, 20, 272, 232), "МАТЧ")
    d.text((30, 44), ctx["strategy"].upper(), font=font(16, True), fill=AMBER)
    d.text((30, 66), f"vs {ctx['difficulty']}", font=font(12), fill=MUTED)
    d.text((30, 96), f"{ctx['score'][0]} : {ctx['score'][1]}", font=font(40, True), fill=TXT)
    d.text((30, 146), f"партии {ctx['games'][0]}:{ctx['games'][1]}",
           font=font(13), fill=MUTED)
    d.text((30, 166), f"очко {ctx['point_no']} / {ctx['point_total']}",
           font=font(13), fill=MUTED)
    colour = CYAN if ctx["server"] == "A" else RED
    d.text((30, 190), f"подача: {'наша' if ctx['server'] == 'A' else 'соперника'}",
           font=font(13, True), fill=colour)

    # right: rally telemetry
    panel(d, (1008, 20, 1262, 232), "РОЗЫГРЫШ")
    d.text((1020, 44), ctx["serve_name"], font=font(15, True), fill=AMBER)
    d.text((1020, 68), f"удар {ctx['stroke_no']} / {ctx['strokes']}",
           font=font(13), fill=TXT)
    d.text((1020, 90), f"длина: {ctx['strokes']} уд.", font=font(13), fill=MUTED)
    d.text((1020, 110), f"защита: {ctx['expected'] or '—'}", font=font(12), fill=MUTED)
    metric = ctx.get("metric")
    if metric:
        d.text((1020, 140), "СТАТИСТИКА", font=font(11, True), fill=CYAN)
        for i, line in enumerate(metric):
            d.text((1020, 158 + i * 18), line, font=font(12), fill=MUTED)
    if ctx.get("long"):
        d.text((1020, 206), "◆ МНОГОУДАРНЫЙ", font=font(12, True), fill=GREEN)

    # rule of the bounce: readable state for the current contact
    rule = ctx.get("rule")
    if rule:
        panel(d, (18, 240, 272, 296), "ПРАВИЛО УДАРА", GREEN if rule["ok"] else RED)
        d.text((28, 264), rule["text"], font=font(11, True),
               fill=GREEN if rule["ok"] else RED)
        d.text((28, 280), rule["sub"], font=font(10), fill=MUTED)

    # bottom: timeline + result caption
    panel(d, (18, 596, 1262, 702), "ТАЙМЛАЙН")
    tx0, tx1, ty = 34, 1246, 640
    d.line([tx0, ty, tx1, ty], fill=GRID_LINE, width=3)
    total = max(1, ctx["frame_total"])
    for r in ctx["marks"]:
        cx = tx0 + (tx1 - tx0) * (r["frame"] / total)
        col = GREEN if r["long"] else MUTED
        d.line([cx, ty - 5, cx, ty + 5], fill=col, width=2 if r["long"] else 1)
    px = tx0 + (tx1 - tx0) * (ctx["frame"] / total)
    d.line([px, ty - 12, px, ty + 12], fill=AMBER, width=3)
    d.text((34, 656), ctx["caption"], font=font(15, True), fill=TXT)
    d.text((34, 678), ctx["subcaption"], font=font(12), fill=MUTED)


# ------------------------------------------------------------- trajectory
def draw_bounce(img, d, landing, ok=True):
    """Mark where the ball touched the table and whose half that was."""
    px, py = m2px(landing[0], landing[1])
    colour = GREEN if ok else RED
    for r in (16, 26):
        d.ellipse([px - r, py - r, px + r, py + r], outline=colour, width=1)
    half = "половина A" if landing[0] < 0 else "половина B"
    d.text((px, py - 30), f"отскок · {half}", font=font(10, True),
           fill=colour, anchor="mm")


def stroke_paths(point):
    """Turn the stroke log of one point into drawable, *continuous* paths.

    Every stroke starts exactly where the previous one finished (the landing
    point the opponent has to reach), so the ball never jumps between strokes.
    The serve is the only stroke that starts from the server's own end line.
    """
    paths, sides, starts = [], [], []
    prev_end = None
    for s in point["strokes"]:
        striker = s["player"]
        if prev_end is None:
            start = (-C.TABLE_LENGTH / 2 - 0.06, 0.0) if striker == "A" \
                else (C.TABLE_LENGTH / 2 + 0.06, 0.0)
        else:
            start = prev_end

        landing = (float(s["landing"][0]), float(s["landing"][1]))
        if s["ok"] is False and s["reason"] == "net":
            # the ball dies at the net instead of crossing it
            stop_at_net = (0.0, float(landing[1]))
            x, y, h = stroke_trajectory(stop_at_net, s["speed"], s["spin"], n=40,
                                        start=start)
            h = h * np.linspace(1.0, 0.12, len(h))
            landing = stop_at_net
        else:
            x, y, h = stroke_trajectory(landing, s["speed"], s["spin"], n=40,
                                        start=start)
        paths.append((x, y, h))
        sides.append(striker)
        starts.append(start)
        prev_end = landing
    return paths, sides, starts


def render(args):
    t0 = time.time()
    outcome = play_match(strategy_name=args.strategy, difficulty=args.difficulty,
                         rules_name=args.rules, seed=args.seed,
                         best_of=args.best_of, save=not args.no_ledger)
    points = outcome.points

    # ---- pass 1: plan the timeline -------------------------------------
    plan, frame = [], 0
    for p in points:
        entry = dict(p)
        # the intro card is baked before the first rally, so every timecode
        # carries that offset - otherwise seeking lands 1.5 s early
        entry["frame_start"] = frame + INTRO_FRAMES
        entry["stroke_paths"], entry["sides"], entry["stroke_starts"] = stroke_paths(p)
        frame += SERVE_CARD_FRAMES + FLIGHT_FRAMES * max(1, len(p["strokes"])) + RESULT_FRAMES
        entry["frame_end"] = frame + INTRO_FRAMES
        plan.append(entry)

    frame_total = frame + INTRO_FRAMES + OUTRO_FRAMES
    fps = args.fps
    duration = frame_total / fps
    marks = [{"frame": r["frame_start"], "long": len(r["strokes"]) >= media.LONG_RALLY_THRESHOLD}
             for r in plan]
    frame = 0          # restart the render counter: the planning pass consumed it

    running_wins = 0
    running_strokes = 0
    serve_points = serve_wins = 0
    rallies = []

    # ---- pass 2: draw --------------------------------------------------
    def frames():
        nonlocal frame, running_wins, running_strokes, serve_points, serve_wins
        # intro
        for i in range(INTRO_FRAMES):
            img, d = base_frame()
            draw_players(d)
            frame += 1
            a = min(1.0, i / 15.0)
            col = tuple(int(BG[j] + (AMBER[j] - BG[j]) * a) for j in range(3))
            d.text((W // 2, 300), "ПОЛНЫЙ МАТЧ", font=font(56, True), fill=col, anchor="mm")
            d.text((W // 2, 366),
                   f"{args.strategy}  vs  {DIFFICULTIES[args.difficulty]['label']}"
                   f"  ·  {args.rules}",
                   font=font(22, True), fill=TXT, anchor="mm")
            d.text((W // 2, 404),
                   f"партии до {args.best_of}  ·  seed {args.seed}  ·  "
                   f"многоударный розыгрыш — от {media.LONG_RALLY_THRESHOLD} ударов",
                   font=font(15), fill=MUTED, anchor="mm")
            yield img, {"stage": "intro"}

        for idx, p in enumerate(plan, start=1):
            paths, sides = p["stroke_paths"], p["sides"]
            starts = p["stroke_starts"]
            strokes = max(1, len(p["strokes"]))
            is_long = strokes >= media.LONG_RALLY_THRESHOLD
            serve_points += 1 if p["server"] == "A" else 0

            base = {
                "strategy": args.strategy, "difficulty": args.difficulty,
                "score": p["score"]["points"], "games": p["score"]["games"],
                "point_no": idx, "point_total": len(plan), "server": p["server"],
                "serve_name": p["serve_name"], "strokes": strokes,
                "expected": p["expected_arm"], "long": is_long,
                "marks": marks, "frame_total": frame_total,
            }

            # serve card
            for f in range(SERVE_CARD_FRAMES):
                img, d = base_frame()
                draw_players(d, p["server"])
                ctx = dict(base, frame=frame, stroke_no=1,
                           rule={"ok": True,
                                 "text": "подача: подброс, отскок обязателен",
                                 "sub": "затем мяч обязан упасть на половине соперника"},
                           caption=f"ОЧКО {idx} · подача {p['serve_name']}",
                           subcaption=f"P(приёма) задаётся моделью · "
                                      f"соперник ждёт подачу "
                                      f"{(p['expected_arm'] + 1) if p['expected_arm'] is not None else '—'}")
                hud(img, d, ctx)
                yield img, ctx
                frame += 1

            # rally
            stroke_marks = []
            for si, (path, side) in enumerate(zip(paths, sides), start=1):
                n = len(path[0])
                info = p["strokes"][si - 1]
                legal = bool(info.get("legal_contact", True))
                bounced = int(info.get("bounces_before", 1))
                for f in range(FLIGHT_FRAMES):
                    # cover the path exactly: f=0 sits on the previous landing,
                    # the last frame sits on the new landing - no jump
                    k = int(round(f / max(1, FLIGHT_FRAMES - 1) * (n - 1)))
                    k = min(k, n - 1)
                    if f == 0:
                        stroke_marks.append({"stroke": si, "player": side,
                                             "start_s": round(frame / fps, 3)})
                    # the frame counter already includes the intro card here
                    img, d = base_frame()
                    draw_players(d, side, (path[0][k], path[1][k]))
                    draw_ball(img, d, path, k, AMBER if side == "A" else (255, 150, 120))
                    if f >= FLIGHT_FRAMES - 3:
                        draw_bounce(img, d, (path[0][-1], path[1][-1]), ok=legal)
                    if si == 1:
                        rule = {"ok": True,
                                "text": "подача: подброс, отскок обязателен",
                                "sub": "мяч должен упасть у себя, затем у соперника"}
                    else:
                        rule = {"ok": True,
                                "text": "удар разрешён: отскок на своей половине",
                                "sub": f"отскоков на своей половине до удара: {bounced}"}
                    ctx = dict(base, frame=frame, stroke_no=si, rule=rule,
                               caption=f"ОЧКО {idx} · удар {si}/{strokes} · {p['serve_name']}",
                               subcaption=("наша сторона" if side == "A" else "соперник")
                               + f" · длина розыгрыша {strokes} уд.")
                    hud(img, d, ctx)
                    yield img, ctx
                    frame += 1

            # result
            won = p["winner"] == "A"
            running_wins += 1 if won else 0
            running_strokes += strokes
            if p["server"] == "A" and won:
                serve_wins += 1
            metric = [f"средняя длина: {running_strokes / idx:.2f} уд.",
                      f"очков за нами: {running_wins}/{idx}",
                      f"наша подача: {serve_wins}/{serve_points}"]
            for f in range(RESULT_FRAMES):
                img, d = base_frame()
                draw_players(d)
                if paths:
                    draw_ball(img, d, paths[-1], len(paths[-1][0]) - 1,
                              AMBER if sides[-1] == "A" else (255, 150, 120))
                    draw_bounce(img, d, (paths[-1][0][-1], paths[-1][1][-1]),
                                ok=bool(p["strokes"][-1].get("legal_contact", True)))
                fault = p["reason"] == "volley_fault"
                ctx = dict(base, frame=frame, stroke_no=strokes, metric=metric,
                           rule={"ok": not fault,
                                 "text": ("НАРУШЕНИЕ: удар до отскока на своей половине"
                                          if fault else "очко разыграно по правилу"),
                                 "sub": ("мяч не отскочил на половине бьющего" if fault
                                         else "все удары выполнены после отскока")},
                           caption=("ОЧКО ЗА НАМИ" if won else "ОЧКО СОПЕРНИКУ")
                           + f" · {p['reason']} · {p['score']['points'][0]}:{p['score']['points'][1]}",
                           subcaption=f"после {strokes} ударов · "
                                      f"{'многоударный' if is_long else 'короткий'} розыгрыш")
                hud(img, d, ctx)
                yield img, ctx
                frame += 1

            rallies.append({
                "id": f"p{idx:03d}",
                "start_s": round(p["frame_start"] / fps, 3),
                "end_s": round(p["frame_end"] / fps, 3),
                "server": p["server"],
                "serve_arm": p["serve_arm"],
                "serve_name": p["serve_name"],
                "expected_arm": p["expected_arm"],
                "strokes": strokes,
                "winner": p["winner"],
                "reason": p["reason"],
                "long": is_long,
                "stroke_timecodes": stroke_marks,
                "violations": p.get("violations", 0),
                "bounce_log": p.get("bounce_log"),
                "score_before": p["score"]["points"],
                "games": p["score"]["games"],
            })

        # outro
        final = outcome.record
        for i in range(OUTRO_FRAMES):
            img, d = base_frame()
            draw_players(d)
            ctx = dict(strategy=args.strategy, difficulty=args.difficulty,
                       score=final["score"]["points"], games=final["score"]["games"],
                       point_no=len(plan), point_total=len(plan), server="A",
                       serve_name="—", strokes=0, expected=None, long=False,
                       marks=marks, frame=frame, frame_total=frame_total, stroke_no=0,
                       metric=[f"розыгрышей: {len(plan)}",
                               f"многоударных: {sum(1 for r in rallies if r['long'])}"],
                       caption=("МАТЧ ВЫИГРАН" if final["we_won"] else "МАТЧ ПРОИГРАН")
                       + f" · {final['score']['text']}",
                       subcaption=f"средняя длина розыгрыша "
                                  f"{final['stats']['mean_rally_length']:.2f} уд.")
            hud(img, d, ctx)
            yield img, ctx
            frame += 1

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    import imageio_ffmpeg
    writer = imageio_ffmpeg.write_frames(
        args.out, (W, H), fps=fps, codec="libx264", quality=7,
        pix_fmt_in="rgb24", pix_fmt_out="yuv420p", macro_block_size=None,
        ffmpeg_log_level="error", output_params=["-movflags", "+faststart"])
    writer.send(None)
    drawn = 0
    for frame_img, _ctx in frames():
        writer.send(frame_img.tobytes())
        drawn += 1
    writer.close()

    doc = media.build_index(
        match_id=os.path.splitext(os.path.basename(args.out))[0],
        video={"path": os.path.relpath(args.out, C.RESULTS_DIR).replace("\\", "/"),
               "duration_s": round(drawn / fps, 3), "fps": fps, "size": [W, H]},
        rallies=rallies, fps=fps,
        extra={"match": outcome.record,
               "overlays": {"baked": ["score", "stroke counter", "rally length",
                                      "timeline", "long-rally marks"],
                            "interactive": ["data panels", "rally list",
                                            "statistics", "toggle"]}})
    if not args.no_clips:
        cut = media.cut_clips(args.out, doc)
        if cut:
            print(f"клипы многоударных розыгрышей: {len(cut)}")
    report = media.validate_index(doc)
    media.save_index(doc, args.index)
    with open(args.meta, "w", encoding="utf-8") as fh:
        json.dump({"match": outcome.record, "index_summary": media.index_summary(doc),
                   "validation": report, "render_seconds": round(time.time() - t0, 1)},
                  fh, ensure_ascii=False, indent=2)

    print(f"видео        : {args.out} ({drawn} кадров, {drawn / fps:.1f} с, "
          f"{os.path.getsize(args.out) / 1024 / 1024:.1f} МБ)")
    print(f"индекс       : {args.index}")
    print(f"мета         : {args.meta}")
    print(f"валидация    : {'OK' if report['ok'] else 'ОШИБКИ: ' + '; '.join(report['problems'][:4])}")
    print(f"розыгрышей   : {doc['rally_count']}, многоударных {doc['long_rally_count']}")
    print(f"рендер занял : {time.time() - t0:.1f} с")
    return doc, report


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strategy", default="thompson")
    ap.add_argument("--difficulty", choices=list(DIFFICULTIES), default="hard")
    ap.add_argument("--rules", choices=list(RULES), default="table_tennis")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--best-of", type=int, default=3)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", default=os.path.join(C.RESULTS_DIR, "full_match.mp4"))
    ap.add_argument("--index", default=media.DEFAULT_INDEX)
    ap.add_argument("--meta", default=os.path.join(C.RESULTS_DIR, "full_match_meta.json"))
    ap.add_argument("--no-clips", action="store_true")
    ap.add_argument("--no-ledger", action="store_true")
    return ap.parse_args(argv)


if __name__ == "__main__":
    render(parse_args())
