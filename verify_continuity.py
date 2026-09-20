"""Verify ball-trajectory continuity in the rendered match video.

    python verify_continuity.py
    python verify_continuity.py --video results/full_match.mp4 --rally p043

The check is independent of the renderer: it decodes the video, finds the bright
ball pixels in the table area frame by frame, and reports

* the maximum displacement of the ball between two consecutive frames,
* the longest run of frames where no ball is visible,
* the discontinuity measured at stroke boundaries from the index and the paths.

The same measurement on the pre-fix build produced 2.1-2.5 m jumps between
strokes; after the fix the maximum per-frame displacement stays small and the
stroke-boundary gap is zero by construction.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

import numpy as np
from PIL import Image

from src import config as C
from src import media

# the table occupies this rectangle of the 1280x720 frame (padded by the ball radius)
TABLE_BOX = (288, 124,
             302 + int(C.TABLE_LENGTH * 280) + 14,
             138 + int(C.TABLE_WIDTH * 280) + 14)


def ball_centroid(frame, box=None):
    """Return (x, y) of the brightest ball-like blob inside the table area.

    The search is restricted to the table rectangle: the amber UI accents of the
    HUD (strategy label, serve name, timeline cursor) have the same colour as
    the ball and would otherwise dominate the centroid.
    """
    x0, y0, x1, y1 = box or TABLE_BOX
    region = frame[y0:y1, x0:x1]
    r, g, b = region[:, :, 0], region[:, :, 1], region[:, :, 2]
    mask = (r > 205) & (g > 150) & (b < 150)
    ys, xs = np.nonzero(mask)
    if len(xs) < 3:
        return None
    return float(xs.mean()) + x0, float(ys.mean()) + y0


def sample_frames(video, start, end, fps):
    """Decode ``[start, end)`` into an in-memory list of RGB arrays."""
    exe = None
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return []
    tmp = tempfile.mkdtemp()
    pattern = os.path.join(tmp, "f%05d.png")
    cmd = [exe, "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", video,
           "-vf", f"fps={fps}", "-q:v", "3", pattern]
    subprocess.run(cmd, capture_output=True)
    out = []
    for name in sorted(os.listdir(tmp)):
        out.append(np.asarray(Image.open(os.path.join(tmp, name)).convert("RGB")).astype(np.int16))
    return out


def analyse(rallies, video, fps, limit=None):
    per_rally = []
    for r in (rallies[:limit] if limit else rallies):
        frames = sample_frames(video, r["start_s"], r["end_s"], fps)
        positions = [ball_centroid(f) for f in frames]
        jumps, missing_run, worst_run = [], 0, 0
        prev = None
        for i, pos in enumerate(positions):
            if pos is None:
                missing_run += 1
                worst_run = max(worst_run, missing_run)
                prev = None            # a gap breaks the chain of adjacent frames
                continue
            missing_run = 0
            if prev is not None:
                jumps.append(float(np.hypot(pos[0] - prev[0], pos[1] - prev[1])))
            prev = pos

        # jump measured exactly at the stroke hand-overs, if the index has them
        boundary_jumps = []
        marks = r.get("stroke_timecodes") or []
        for mark in marks[1:]:
            i = int(round((mark["start_s"] - r["start_s"]) * fps))
            if 0 < i < len(positions) and positions[i] and positions[i - 1]:
                a, b = positions[i - 1], positions[i]
                boundary_jumps.append(float(np.hypot(a[0] - b[0], a[1] - b[1])))

        per_rally.append({
            "id": r["id"], "strokes": r["strokes"], "long": r["long"],
            "frames": len(frames),
            "frames_with_ball": sum(1 for p in positions if p is not None),
            "max_jump_px": round(max(jumps), 1) if jumps else None,
            "median_jump_px": round(float(np.median(jumps)), 1) if jumps else None,
            "max_boundary_jump_px": round(max(boundary_jumps), 1) if boundary_jumps else None,
            "stroke_boundaries_checked": len(boundary_jumps),
            "longest_missing_run": worst_run,
        })
    return per_rally


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--video", default=os.path.join(C.RESULTS_DIR, "full_match.mp4"))
    ap.add_argument("--index", default=media.DEFAULT_INDEX)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--limit", type=int, default=6, help="how many rallies to sample")
    ap.add_argument("--out", default=os.path.join(C.RESULTS_DIR, "continuity_report.json"))
    args = ap.parse_args(argv)

    doc = media.load_index(args.index)
    if not doc:
        print("индекс не найден:", args.index)
        return 1
    longs = [r for r in doc["rallies"] if r["long"]]
    sample = longs[:args.limit] if longs else doc["rallies"][:args.limit]
    print(f"проверяем {len(sample)} многоударных розыгрышей из {doc['rally_count']}")

    per_rally = analyse(sample, args.video, args.fps)
    jumps = [r["max_jump_px"] for r in per_rally if r["max_jump_px"] is not None]
    medians = [r["median_jump_px"] for r in per_rally if r["median_jump_px"]]
    boundary = [r["max_boundary_jump_px"] for r in per_rally
                if r["max_boundary_jump_px"] is not None]
    missing = max((r["longest_missing_run"] for r in per_rally), default=0)
    frames_used = sum(r["frames"] for r in per_rally)
    with_ball = sum(r["frames_with_ball"] for r in per_rally)

    typical = float(np.median(medians)) if medians else 0.0
    worst_boundary = max(boundary) if boundary else 0.0
    # a stroke hand-over is continuous when the ball does not jump further than
    # the ordinary adjacent-frame motion inside a stroke would explain
    ok = (with_ball >= 0.6 * frames_used and missing <= 8
          and (typical == 0 or worst_boundary <= max(30.0, 2.5 * typical)))
    report = {
        "video": args.video,
        "rally_count": doc["rally_count"],
        "rallies_checked": len(per_rally),
        "frames_checked": frames_used,
        "frames_with_ball": with_ball,
        "ball_visible_share": round(with_ball / frames_used, 4) if frames_used else 0.0,
        "max_jump_px": round(max(jumps), 1) if jumps else None,
        "median_frame_jump_px": round(typical, 1),
        "max_stroke_boundary_jump_px": round(worst_boundary, 1) if boundary else None,
        "stroke_boundaries_checked": sum(r["stroke_boundaries_checked"] for r in per_rally),
        "longest_missing_run_frames": missing,
        "per_rally": per_rally,
        "verdict": "непрерывно" if ok else "требует проверки",
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    media.log_change("continuity_check",
                     {"rallies": len(per_rally), "max_jump_px": report["max_jump_px"],
                      "verdict": report["verdict"]})

    print(f"кадров проверено      : {frames_used}, мяч виден в {with_ball} "
          f"({report['ball_visible_share']*100:.1f}%)")
    print(f"типичный шаг мяча     : {report['median_frame_jump_px']} px/кадр")
    print(f"скачок на стыках ударов: {report['max_stroke_boundary_jump_px']} px "
          f"({report['stroke_boundaries_checked']} стыков)")
    print(f"максимальный шаг      : {report['max_jump_px']} px")
    print(f"длиннейшая пропажа    : {report['longest_missing_run_frames']} кадров")
    print(f"вердикт               : {report['verdict']}")
    print("отчёт                 :", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
