# AGENTS.md — how to work in this repository

Monte-Carlo study of serve-selection strategies in table tennis with a match engine and animations. The project lives in `src/`; tests are in `tests/`; the research report is in `docs/`.

## Quick start

```bash
python -m pip install -r requirements-dev.txt
pytest -q
ruff check src tests
```

The tests must print a passing summary and exit `0`.

## Checks

| What | Command | Expectation |
|---|---|---|
| Tests | `pytest -q` | exit 0 |
| Lint | `ruff check src tests` | exit 0 |
| Documentation | `ghagent doc --root .` | exit 0 |
| Hygiene | `ghagent audit .` | exit 0 |

## Rules

1. The seed contract is public API: do not reorder `STRATEGY_ORDER` or change `strategy_seed`
   without a separate discussion.
2. Change the rally model or the matrix only together with `docs/RESEARCH.md` and regenerated
   results.
3. Animations must replay recorded traces; do not generate random episodes in the renderer.
4. No secrets or absolute machine paths in the tree: use placeholders.
5. Text files are UTF-8 without BOM and use LF line endings.

## Do not

- Commit API keys, private paths or personal e-mail addresses.
- Rewrite the CHANGELOG from the commit log without a human review.
- Publish a wiki or release without verifying it first.

## Layout

```text
src/      simulation, animation and statistics code
tests/    pytest suite
docs/     research report and research notes
results/  generated figures, GIFs and reports
```
