import shutil

import pytest

from kubepilot.expert import backward, forward
from kubepilot.optimization import NODES, WORKLOADS, genetic, hill_climb, solve, validate
from kubepilot.prolog import infer

INITIAL = (0, 1, 0, 1, 2, 2, 0)


def test_csp_prunes_and_rejects_capacity():
    result = solve()
    assert result["trace"] and not validate(result["assignment"])
    assert validate((0,) * len(WORKLOADS))
    assert solve(WORKLOADS, NODES[:1])["assignment"] is None


def test_hill_climbing_converges():
    placement, steps = hill_climb(INITIAL)
    assert not validate(placement)
    assert steps[-1]["accepted"] is None
    assert all(a["fitness"] < b["fitness"] for a, b in zip(steps, steps[1:], strict=False))


def test_genetic_is_reproducible_and_preserves_elites():
    placement, steps = genetic(INITIAL, 27)
    assert (placement, steps) == genetic(INITIAL, 27)
    assert not validate(placement)
    assert all(a["fitness"] <= b["fitness"] for a, b in zip(steps, steps[1:], strict=False))


def test_expert_proof():
    facts = {"replica_shortfall", "scaled_below_baseline", "lab_target"}
    assert [row["rule"] for row in forward(facts)] == ["R4", "R5"]
    assert backward("candidate_lab_recovery", facts)["proven"]
    assert not backward("candidate_lab_recovery", facts - {"lab_target"})["proven"]


@pytest.mark.skipif(not shutil.which("swipl"), reason="SWI-Prolog unavailable")
def test_prolog_recursive_inference_and_backtracking():
    graph = {"gateway": ["checkout"], "checkout": ["payment"], "payment": ["gateway"]}
    response = infer(graph, {"payment": ["replica_shortfall", "OOMKilled"]})
    assert response["available"]
    assert {"consumer": "gateway", "provider": "payment"} in response["dependencies"]
    assert {"service": "gateway", "hypothesis": "dependency_outage"} in response["hypotheses"]
    assert {"service": "payment", "hypothesis": "memory_exhaustion"} in response["hypotheses"]
