import pytest

from kubepilot.search import ALGORITHMS, Edge, dependencies, recovery_search, search

A, B, C, Z = ("A",), ("B",), ("C",), ("Z",)
EDGES = {
    A: (Edge(B, "direct", 9), Edge(C, "detour", 1)),
    B: (Edge(A, "cycle", 1),),
    C: (Edge(B, "finish", 1),),
    Z: (),
}


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_search_reachable_and_cyclic_unreachable(algorithm):
    hit = search(algorithm, A, B, EDGES.__getitem__, lambda state: int(state == A))
    assert hit["found"] and hit["path"][0] == A and hit["path"][-1] == B
    assert hit["trace"]
    if algorithm in ("UCS", "A*"):
        assert hit["cost"] == 2
    if algorithm in ("BFS", "IDS"):
        assert len(hit["actions"]) == 1
    miss = search(algorithm, A, Z, EDGES.__getitem__, max_depth=4)
    assert not miss["found"]


def test_search_bounds():
    with pytest.raises(ValueError):
        search("invalid", A, B, EDGES.__getitem__)
    assert search("BFS", A, B, EDGES.__getitem__, budget=1)["limited"]
    with pytest.raises(ValueError):
        search("UCS", A, B, lambda _: [Edge(B, "invalid", -1)])


def test_dependencies_and_preconditions():
    graph = {"checkout": ["payment"], "payment": [], "gateway": ["checkout"]}
    assert dependencies(graph, "payment")["paths"]["gateway"] == (
        "payment",
        "checkout",
        "gateway",
    )
    assert dependencies(graph, "payment", "DFS")["order"] == ["payment", "checkout", "gateway"]
    plan = recovery_search(graph, ["checkout", "payment"], "A*")
    assert plan["actions"] == ("Restore payment", "Restore checkout")
    assert plan["cost"] == 4
