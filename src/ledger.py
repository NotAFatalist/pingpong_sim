"""Persistent match ledger: every finished match is written down.

Storage is JSON Lines (one match per line), which survives restarts, is trivial
to inspect with any text tool and needs no server.  The interactive match
centre reads the same file, so a match played in one session is visible in the
history after a page reload.
"""
import json
import os
from datetime import datetime

from . import config as C

LEDGER_NAME = "matches.jsonl"


def ledger_path(path=None):
    """Resolve the ledger location (default: results/matches.jsonl)."""
    return path or os.path.join(C.RESULTS_DIR, LEDGER_NAME)


def append_match(record, path=None):
    """Append one finished match; returns the path written to."""
    target = ledger_path(path)
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    record = dict(record)
    record.setdefault("timestamp", datetime.now().isoformat(timespec="seconds"))
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return target


def load_matches(path=None):
    """Read the ledger, skipping malformed lines instead of failing."""
    target = ledger_path(path)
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
    return out


def summary_line(record, index=None):
    """One-line human summary of a match record."""
    score = record.get("score", {})
    if isinstance(score, dict):
        text = score.get("text") or f'{score.get("sets", [0, 0])[0]}:{score.get("sets", [0, 0])[1]}'
    else:
        text = str(score)
    prefix = f"{index:>3}. " if index is not None else ""
    return (f"{prefix}{record.get('timestamp', '?')}  "
            f"{record.get('rules', '?'):<12} "
            f"{record.get('strategy', '?'):<14} "
            f"vs {record.get('difficulty', '?'):<6} "
            f"| {text:<18} | победитель: {record.get('winner', '?')}")


def history_text(matches, limit=None):
    """Formatted history, with a clear empty state."""
    if not matches:
        return ("История матчей пуста. Сыграйте матч командой:\n"
                "    python run_full_match.py --strategy thompson --difficulty hard")
    lines = [f"История матчей ({len(matches)} записей):", ""]
    shown = matches if limit is None else matches[-limit:]
    start = len(matches) - len(shown) + 1
    for offset, rec in enumerate(shown):
        lines.append(summary_line(rec, start + offset))
    return "\n".join(lines)


def aggregate_stats(matches):
    """Aggregate statistics over the ledger, for the match centre and reports."""
    if not matches:
        return {"matches": 0}
    wins = sum(1 for m in matches if m.get("winner") == "A")
    lengths = [m.get("stats", {}).get("mean_rally_length", 0.0) for m in matches]
    return {
        "matches": len(matches),
        "server_wins": wins,
        "server_win_rate": wins / len(matches),
        "mean_rally_length": sum(lengths) / len(lengths),
        "strategies": sorted({m.get("strategy", "?") for m in matches}),
        "difficulties": sorted({m.get("difficulty", "?") for m in matches}),
    }
