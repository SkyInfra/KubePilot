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


def test_weighted_algorithms_match_independent_relaxation():
    from random import Random

    rng = Random(42)
    vertices = [(str(i),) for i in range(7)]
    start, goal = vertices[0], vertices[-1]
    for _ in range(35):
        graph = {
            state: [
                Edge(target, "move", rng.randrange(10))
                for target in vertices
                if target != state and rng.random() < 0.45
            ]
            for state in vertices
        }
        # Bellman–Ford relaxation toward a fixed goal gives an independent distance oracle.
        distance = dict.fromkeys(vertices, float("inf"))
        distance[goal] = 0
        for _ in range(len(vertices) - 1):
            updated = {
                state: min(
                    [distance[state]] + [edge.cost + distance[edge.state] for edge in graph[state]]
                )
                for state in vertices
            }
            distance = updated
        heuristic = {
            state: rng.randrange(int(value) + 1) if value < float("inf") else 0
            for state, value in distance.items()
        }
        for name in ("UCS", "A*"):
            result = search(name, start, goal, graph.__getitem__, heuristic.__getitem__)
            if distance[start] == float("inf"):
                assert not result["found"]
            else:
                assert result["cost"] == distance[start]
                assert result["path"][0] == start and result["path"][-1] == goal
