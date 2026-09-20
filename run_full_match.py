"""Play a complete match: real serves, returns, rallies and refereeing.

    python run_full_match.py --strategy thompson --difficulty hard
    python run_full_match.py --rules tennis --difficulty pro --best-of 3
    python run_full_match.py --difficulty easy --no-save --quiet

On every own serve our side picks the serve type with a bandit strategy and is
rewarded with the point if it wins it; the opponent is an adaptive AI player.
The finished match is written to the match ledger (`results/matches.jsonl`).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

from src import config as C
from src.ai import DIFFICULTIES, difficulty_table
from src.matchplay import final_banner, play_match
from src.rules import RULES
from src.strategies import STRATEGY_ORDER


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strategy", choices=list(STRATEGY_ORDER), default="thompson")
    ap.add_argument("--difficulty", choices=list(DIFFICULTIES), default="medium")
    ap.add_argument("--rules", choices=list(RULES), default="table_tennis")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--best-of", type=int, default=None,
                    help="number of games (table tennis) or sets (tennis)")
    ap.add_argument("--ledger", default=None, help="ledger path override")
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--json-out", default=None,
                    help="also dump the full match log to this file")
    ap.add_argument("--presets", action="store_true",
                    help="print the difficulty presets and exit")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if args.presets:
        print("Уровни сложности ИИ-соперника:")
        print(f"  {'ключ':<8} {'название':<10} {'уровень':>8} {'адаптация':>10} {'риск':>6}")
        for key, label, level, adaptation, risk in difficulty_table():
            print(f"  {key:<8} {label:<10} {level:>8.2f} {adaptation:>10.2f} {risk:>6.2f}")
        return 0

    print(f"Матч: {args.rules}, стратегия {args.strategy}, "
          f"соперник {DIFFICULTIES[args.difficulty]['label']}, seed {args.seed}")
    outcome = play_match(strategy_name=args.strategy,
                         difficulty=args.difficulty,
                         rules_name=args.rules,
                         seed=args.seed,
                         best_of=args.best_of,
                         save=not args.no_save,
                         ledger=args.ledger,
                         verbose=not args.quiet)

    print(final_banner(outcome))
    if args.json_out:
        outcome.to_json(args.json_out)
        print("полный лог матча:", args.json_out)
    if not args.no_save:
        print("запись добавлена в историю матчей (results/matches.jsonl)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
