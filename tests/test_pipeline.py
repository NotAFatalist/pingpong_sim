"""End-to-end smoke test of the quick pipeline (no plots, no animation)."""
import json
import os

import pytest

from src import config as C


def test_quick_run_writes_metrics(tmp_path, monkeypatch):
    # run inside a scratch directory so the shipped results/ are never touched
    monkeypatch.chdir(tmp_path)
    from run_simulation import main as run_main
    metrics = run_main(["--rallies", "2000", "--checkpoint-every", "500",
                        "--no-plots"])

    assert metrics["config"]["n_rallies"] == 2000
    assert set(metrics["strategies"]) == {"uniform", "epsilon_greedy",
                                          "ucb1", "thompson"}
    for name, r in metrics["strategies"].items():
        assert r["win_rate_ci95"][0] <= r["win_rate"] <= r["win_rate_ci95"][1]

    # pairwise verdicts exist for all 6 pairs
    assert len(metrics["pairwise_independent"]) == 6

    # uniform must lose to every adaptive strategy on regret
    uni = metrics["strategies"]["uniform"]["total_pseudo_regret"]
    for name in ("epsilon_greedy", "ucb1", "thompson"):
        assert metrics["strategies"][name]["total_pseudo_regret"] < uni

    assert os.path.exists(os.path.join(C.RESULTS_DIR, "metrics.json"))
    assert os.path.exists(os.path.join(C.RESULTS_DIR, "convergence.csv"))
    assert os.path.exists(os.path.join(C.DATA_DIR, "probability_matrix.csv"))


def test_paired_mode(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from run_simulation import main as run_main
    metrics = run_main(["--rallies", "1500", "--checkpoint-every", "500",
                        "--no-plots", "--paired", "--paired-rallies", "800"])
    assert metrics["pairwise_paired"] is not None
    assert len(metrics["pairwise_paired"]) == 6
