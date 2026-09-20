"""Media layer: the rally index, its schema, validation and change log.

The match centre does not parse the video - it reads an index (a manifest) that
maps every rally to a timecode range and carries the numbers the FUI overlays
show.  Keeping the index separate means the page can be rebuilt, searched and
filtered without touching the footage, and a missing or broken index degrades
into an explicit error state instead of a blank screen.

Layout on disk
--------------
``results/rally_index.json``   the manifest (schema ``pingpong.rally_index/v1``)
``results/media_changelog.jsonl``  append-only log: who changed what and when
``results/clips/``             optional per-rally clips cut from the full video
"""
import json
import os
import subprocess
from datetime import datetime

from . import config as C

INDEX_VERSION = "pingpong.rally_index/v1"
LONG_RALLY_THRESHOLD = 4        # strokes: from this length a rally is "long"
DEFAULT_INDEX = os.path.join(C.RESULTS_DIR, "rally_index.json")
DEFAULT_CHANGELOG = os.path.join(C.RESULTS_DIR, "media_changelog.jsonl")


# --------------------------------------------------------------- change log
def log_change(action, detail, path=None, actor="build-pipeline"):
    """Append one line to the media change log (append-only, never rewritten)."""
    target = path or DEFAULT_CHANGELOG
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "actor": actor,
        "action": action,
        "detail": detail,
    }
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_changelog(path=None, limit=None):
    target = path or DEFAULT_CHANGELOG
    if not os.path.exists(target):
        return []
    out = []
    with open(target, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out[-limit:] if limit else out


# ------------------------------------------------------------------- index
def build_index(match_id, video, rallies, fps=30, long_threshold=LONG_RALLY_THRESHOLD,
                extra=None):
    """Assemble the rally index document.

    ``rallies`` is a list of dicts produced by the video renderer; each must
    carry ``start_s``, ``end_s``, ``strokes`` and ``winner``.
    """
    cleaned = []
    for i, r in enumerate(rallies, start=1):
        item = dict(r)
        item["id"] = item.get("id") or f"p{i:03d}"
        item["index"] = i
        item["duration_s"] = round(float(item["end_s"]) - float(item["start_s"]), 3)
        item["long"] = int(item["strokes"]) >= int(long_threshold)
        cleaned.append(item)

    doc = {
        "schema": INDEX_VERSION,
        "match_id": match_id,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "video": video,
        "thresholds": {"long_rally_strokes": int(long_threshold)},
        "fps": int(fps),
        "rally_count": len(cleaned),
        "long_rally_count": sum(1 for r in cleaned if r["long"]),
        "rallies": cleaned,
    }
    if extra:
        doc.update(extra)
    return doc


def validate_index(doc, tolerance=0.05):
    """Check the index for the errors that would break the player.

    Returns a report dict with ``ok`` plus the individual problems found:
    duplicate ids, non-positive or inverted intervals, overlaps, rallies that
    run past the end of the video, and a long-rally flag that disagrees with
    the configured threshold.
    """
    problems = []
    rallies = doc.get("rallies", [])
    duration = float(doc.get("video", {}).get("duration_s") or 0.0)
    threshold = int(doc.get("thresholds", {}).get("long_rally_strokes",
                                                  LONG_RALLY_THRESHOLD))

    seen = set()
    ordered = sorted(rallies, key=lambda r: float(r.get("start_s", 0)))
    for r in ordered:
        rid = r.get("id")
        if rid in seen:
            problems.append(f"дублирующийся id: {rid}")
        seen.add(rid)
        if float(r.get("end_s", 0)) <= float(r.get("start_s", 0)):
            problems.append(f"{rid}: конец не позже начала")
        if duration and float(r.get("end_s", 0)) > duration + tolerance:
            problems.append(f"{rid}: выход за длительность видео "
                            f"({r.get('end_s')} > {duration})")
        if int(r.get("strokes", 0)) < 1:
            problems.append(f"{rid}: число ударов меньше 1")
        if bool(r.get("long")) != (int(r.get("strokes", 0)) >= threshold):
            problems.append(f"{rid}: признак многоударности не совпадает с порогом")
    for a, b in zip(ordered, ordered[1:]):
        if float(b.get("start_s", 0)) < float(a.get("end_s", 0)) - tolerance:
            problems.append(f"пересечение интервалов: {a.get('id')} и {b.get('id')}")

    if not rallies:
        problems.append("индекс не содержит розыгрышей")

    return {
        "ok": not problems,
        "problems": problems,
        "rallies": len(rallies),
        "long_rallies": sum(1 for r in rallies if r.get("long")),
        "duration_s": duration,
    }


def save_index(doc, path=None):
    """Write the index; the change log always sits next to the index it describes.

    Keeping the log beside the index means tests and scratch builds never touch
    the shipped ``results/media_changelog.jsonl``.
    """
    target = path or DEFAULT_INDEX
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    log_change("index_written", {"path": target, "rallies": doc.get("rally_count"),
                                 "long": doc.get("long_rally_count")},
               path=os.path.join(os.path.dirname(target) or ".", "media_changelog.jsonl"))
    return target


def load_index(path=None):
    target = path or DEFAULT_INDEX
    if not os.path.exists(target):
        return None
    with open(target, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------- clips
def cut_clips(video_path, doc, out_dir=None, only_long=True, max_clips=8):
    """Cut per-rally clips with ffmpeg (stream copy, no re-encode).

    Returns the list of rallies that now carry a ``clip`` path.  If ffmpeg is
    unavailable the index is returned untouched - clips are an enhancement, not
    a prerequisite for the player.
    """
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return []

    out_dir = out_dir or os.path.join(C.RESULTS_DIR, "clips")
    os.makedirs(out_dir, exist_ok=True)
    targets = [r for r in doc["rallies"] if (r["long"] or not only_long)][:max_clips]

    done = []
    for r in targets:
        clip = os.path.join(out_dir, f"{r['id']}.mp4")
        cmd = [exe, "-y", "-ss", f"{float(r['start_s']):.3f}",
               "-to", f"{float(r['end_s']):.3f}", "-i", video_path,
               "-c", "copy", "-movflags", "+faststart", clip]
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode == 0 and os.path.exists(clip):
            r["clip"] = os.path.relpath(clip, C.RESULTS_DIR).replace("\\", "/")
            done.append(r["id"])
    if done:
        log_change("clips_cut", {"count": len(done), "ids": done})
    return done


def index_summary(doc):
    """Short human summary of an index."""
    if not doc:
        return "Индекс розыгрышей не найден."
    return (f"{doc.get('match_id', '?')}: {doc.get('rally_count', 0)} розыгрышей, "
            f"из них многоударных {doc.get('long_rally_count', 0)} "
            f"(порог {doc['thresholds']['long_rally_strokes']} ударов), "
            f"видео {doc.get('video', {}).get('duration_s', '?')} с")


# ------------------------------------------------- trajectory continuity
DEFAULT_GAP_THRESHOLD = 0.15     # metres between the end of one stroke and the start of the next


def stroke_gap(path_a, path_b):
    """Distance between the end of one stroke path and the start of the next."""
    import math
    ex, ey = float(path_a[0][-1]), float(path_a[1][-1])
    sx, sy = float(path_b[0][0]), float(path_b[1][0])
    return math.hypot(ex - sx, ey - sy)


def detect_trajectory_gaps(paths, threshold=DEFAULT_GAP_THRESHOLD, rally_id=None):
    """Find discontinuities between consecutive stroke paths of one rally.

    A gap means the ball would disappear at one point and reappear at another.
    The renderer stitches strokes by construction (each stroke starts exactly at
    the previous landing point), so this function is the audit: it reports what
    a broken input would have produced.
    """
    gaps = []
    for i in range(len(paths) - 1):
        d = stroke_gap(paths[i], paths[i + 1])
        if d > threshold:
            gaps.append({
                "rally": rally_id,
                "from_stroke": i + 1,
                "to_stroke": i + 2,
                "gap_m": round(d, 4),
                "repair": "сшивка: следующий удар начинается в точке приземления",
            })
    return gaps


def trajectory_report(paths_by_rally, threshold=DEFAULT_GAP_THRESHOLD, log_path=None):
    """Audit every rally's paths; returns a report plus a written log entry."""
    all_gaps = []
    rallies_checked = 0
    max_gap = 0.0
    for rally_id, paths in paths_by_rally.items():
        rallies_checked += 1
        for i in range(len(paths) - 1):
            max_gap = max(max_gap, stroke_gap(paths[i], paths[i + 1]))
        all_gaps.extend(detect_trajectory_gaps(paths, threshold, rally_id))
    report = {
        "threshold_m": threshold,
        "rallies_checked": rallies_checked,
        "gaps_found": len(all_gaps),
        "max_gap_m": round(max_gap, 4),
        "gaps": all_gaps,
    }
    log_change("trajectory_audit",
               {"rallies": rallies_checked, "gaps": len(all_gaps),
                "max_gap_m": report["max_gap_m"]},
               path=log_path)
    return report
