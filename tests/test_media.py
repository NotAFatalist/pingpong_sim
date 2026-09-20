"""Tests for the media layer: rally index, validation and the change log."""
import json
import os

import pytest

from src import media


def _rally(i, start, end, strokes=4, rid=None):
    return {"id": rid or f"p{i:03d}", "start_s": start, "end_s": end,
            "strokes": strokes, "winner": "A", "reason": "out",
            "serve_name": "Topspin", "server": "A"}


def _doc(rallies, duration=60.0):
    return media.build_index("test_match",
                             {"path": "full_match.mp4", "duration_s": duration,
                              "fps": 30, "size": [1280, 720]},
                             rallies, fps=30,
                             extra={"match": {"strategy": "thompson"}})


def test_build_index_shape_and_flags():
    doc = _doc([_rally(1, 1.0, 3.0, strokes=3), _rally(2, 3.2, 6.0, strokes=7)])
    assert doc["schema"] == media.INDEX_VERSION
    assert doc["rally_count"] == 2
    assert doc["long_rally_count"] == 1
    assert doc["rallies"][0]["long"] is False
    assert doc["rallies"][1]["long"] is True
    assert abs(doc["rallies"][0]["duration_s"] - 2.0) < 1e-9
    assert doc["thresholds"]["long_rally_strokes"] == media.LONG_RALLY_THRESHOLD
    assert doc["match"]["strategy"] == "thompson"


def test_valid_index_passes():
    doc = _doc([_rally(1, 1.0, 3.0, strokes=3), _rally(2, 3.2, 6.0, strokes=6)])
    report = media.validate_index(doc)
    assert report["ok"], report["problems"]
    assert report["rallies"] == 2 and report["long_rallies"] == 1


def test_validation_catches_duplicate_ids():
    doc = _doc([_rally(1, 1.0, 3.0, rid="dup"), _rally(2, 3.2, 5.0, rid="dup")])
    report = media.validate_index(doc)
    assert not report["ok"]
    assert any("дублирующийся" in p for p in report["problems"])


def test_validation_catches_overlap_and_inverted_interval():
    doc = _doc([_rally(1, 1.0, 5.0), _rally(2, 4.0, 6.0)])
    problems = media.validate_index(doc)["problems"]
    assert any("пересечение" in p for p in problems)

    bad = _doc([{"id": "x", "start_s": 5.0, "end_s": 4.0, "strokes": 3, "winner": "A"}])
    problems = media.validate_index(bad)["problems"]
    assert any("конец не позже начала" in p for p in problems)


def test_validation_catches_past_duration():
    doc = _doc([_rally(1, 58.0, 70.0)], duration=60.0)
    problems = media.validate_index(doc)["problems"]
    assert any("выход за длительность" in p for p in problems)


def test_validation_catches_wrong_long_flag():
    doc = _doc([_rally(1, 1.0, 3.0, strokes=9)])
    doc["rallies"][0]["long"] = False            # lie about it
    problems = media.validate_index(doc)["problems"]
    assert any("многоударности" in p for p in problems)


def test_validation_on_empty_index():
    report = media.validate_index({"rallies": [], "video": {"duration_s": 10}})
    assert not report["ok"]
    assert any("не содержит розыгрышей" in p for p in report["problems"])


def test_index_roundtrip_and_summary(tmp_path):
    path = str(tmp_path / "rally_index.json")
    doc = _doc([_rally(1, 1.0, 3.0, strokes=5)])
    media.save_index(doc, path)
    loaded = media.load_index(path)
    assert loaded["rally_count"] == 1
    summary = media.index_summary(loaded)
    assert "test_match" in summary and "многоударных 1" in summary
    assert media.load_index(str(tmp_path / "missing.json")) is None
    assert "не найден" in media.index_summary(None)


def test_changelog_is_append_only(tmp_path):
    path = str(tmp_path / "media_changelog.jsonl")
    media.log_change("index_written", {"rallies": 3}, path=path, actor="tester")
    media.log_change("clips_cut", {"count": 2}, path=path, actor="tester")
    entries = media.read_changelog(path)
    assert [e["action"] for e in entries] == ["index_written", "clips_cut"]
    assert all(e["actor"] == "tester" and e["timestamp"] for e in entries)
    assert media.read_changelog(path, limit=1)[0]["action"] == "clips_cut"
    assert media.read_changelog(str(tmp_path / "none.jsonl")) == []


def test_malformed_changelog_lines_are_skipped(tmp_path):
    path = str(tmp_path / "log.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{broken\n")
        fh.write(json.dumps({"action": "ok", "actor": "a", "timestamp": "t"}) + "\n")
    assert len(media.read_changelog(path)) == 1


def test_cut_clips_is_optional(tmp_path, monkeypatch):
    """Without an ffmpeg binary the index must survive untouched."""
    doc = _doc([_rally(1, 1.0, 3.0, strokes=8)])
    monkeypatch.setattr(media, "cut_clips",
                        lambda *a, **k: [], raising=False)
    assert media.cut_clips("missing.mp4", doc) == []
    assert "clip" not in doc["rallies"][0]


import numpy as np


def _path(xs, ys):
    return (np.array(xs, dtype=float), np.array(ys, dtype=float))


def test_stroke_gap_measures_the_jump():
    a = _path([0.0, 0.5, 1.0], [0.0, 0.1, 0.2])
    b = _path([-1.4, -0.5, 0.3], [0.2, 0.1, 0.0])
    assert media.stroke_gap(a, b) > 2.0            # the ball jumps back to the striker
    c = _path([1.0, 0.5, 0.0], [0.2, 0.1, 0.0])
    assert media.stroke_gap(a, c) < 1e-9           # continuous hand-over


def test_detect_trajectory_gaps_flags_broken_paths():
    a = _path([0.0, 0.5, 1.0], [0.0, 0.1, 0.2])
    b = _path([-1.4, -0.5, 0.3], [0.2, 0.1, 0.0])
    gaps = media.detect_trajectory_gaps([a, b], rally_id="p007")
    assert len(gaps) == 1
    assert gaps[0]["rally"] == "p007"
    assert gaps[0]["from_stroke"] == 1 and gaps[0]["to_stroke"] == 2
    assert gaps[0]["gap_m"] > 2.0
    assert gaps[0]["repair"]


def test_detect_trajectory_gaps_clean_paths():
    a = _path([0.0, 0.5, 1.0], [0.0, 0.1, 0.2])
    b = _path([1.0, 0.5, 0.0], [0.2, 0.1, 0.0])
    c = _path([0.0, 0.6, 1.1], [0.0, 0.2, 0.3])
    assert media.detect_trajectory_gaps([a, b, c]) == []


def test_trajectory_report_counts_max_gap(tmp_path):
    clean_a = _path([0.0, 1.0], [0.0, 0.1])
    clean_b = _path([1.0, 0.0], [0.1, 0.0])
    broken_a = _path([0.0, 1.0], [0.0, 0.1])
    broken_b = _path([-1.3, 0.0], [0.1, 0.0])
    log = str(tmp_path / "log.jsonl")
    report = media.trajectory_report({"p001": [clean_a, clean_b],
                                      "p002": [broken_a, broken_b]},
                                     log_path=log)
    assert media.read_changelog(log)[0]["action"] == "trajectory_audit"
    assert report["rallies_checked"] == 2
    assert report["gaps_found"] == 1
    assert report["max_gap_m"] > 2.0
    assert report["threshold_m"] == media.DEFAULT_GAP_THRESHOLD


def test_page_builder_produces_self_contained_html(tmp_path):
    from build_match_center import build
    ledger = str(tmp_path / "matches.jsonl")
    from src.ledger import append_match
    append_match({"rules": "table_tennis", "strategy": "thompson", "difficulty": "hard",
                  "winner": "A", "we_won": True, "best_of": 3,
                  "score": {"text": "games 3:1", "games": [3, 1], "points": [0, 0],
                            "sets": [0, 0]},
                  "stats": {"points_played": 40, "mean_rally_length": 4.1,
                            "max_rally_length": 9}}, ledger)
    index_path = str(tmp_path / "rally_index.json")
    media.save_index(_doc([_rally(1, 1.0, 3.0, strokes=6)]), index_path)

    out = str(tmp_path / "match_center.html")
    path, payload = build(out, ledger=ledger, index_path=index_path)
    html = open(path, encoding="utf-8").read()
    assert payload["aggregate"]["matches"] == 1
    assert '"matches"' in html and 'const DATA = {' in html
    assert "Многоударные" in html and "Розыгрыши" in html
    assert "/__DATA__/" not in html
    assert "</html>" in html
