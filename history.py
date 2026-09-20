"""Match history: read the ledger of finished matches.

    python history.py                 # last 10 matches
    python history.py --all
    python history.py --stats
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

from src.ledger import aggregate_stats, history_text, ledger_path, load_matches


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--all", action="store_true", help="show every match")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--stats", action="store_true", help="aggregate statistics")
    ap.add_argument("--ledger", default=None)
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    matches = load_matches(args.ledger)
    print(f"Хранилище: {ledger_path(args.ledger)}")
    print(history_text(matches, limit=None if args.all else args.limit))

    if args.stats:
        agg = aggregate_stats(matches)
        print("\nСводная статистика:")
        if agg["matches"] == 0:
            print("  нет данных")
        else:
            print(f"  матчей всего          : {agg['matches']}")
            print(f"  побед нашей стороны   : {agg['server_wins']} "
                  f"({agg['server_win_rate']*100:.1f}%)")
            print(f"  средняя длина розыгрыша: {agg['mean_rally_length']:.2f} удара")
            print(f"  стратегии             : {', '.join(agg['strategies'])}")
            print(f"  сложности             : {', '.join(agg['difficulties'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
