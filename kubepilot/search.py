"""Manual graph search and dependency-aware recovery planning."""

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from heapq import heappop, heappush, nsmallest
from itertools import count
from time import perf_counter

ALGORITHMS = ("BFS", "DFS", "IDS", "UCS", "A*")
State = tuple[str, ...]


@dataclass(frozen=True)
class Edge:
    state: State
    action: str
    cost: int


def search(
    algorithm: str,
    start: State,
    goal: State,
    expand: Callable[[State], Iterable[Edge]],
    heuristic: Callable[[State], int] = lambda _: 0,
    max_depth: int = 30,
    budget: int = 10_000,
) -> dict:
    if algorithm not in ALGORITHMS or max_depth < 0 or budget < 1:
        raise ValueError("Invalid algorithm or search bounds")
    start_time = perf_counter()
    trace = []
    generated = 0
    peak_frontier = 0
    winner = None
    limited = False
    depths = range(max_depth + 1) if algorithm == "IDS" else (None,)
    for limit in depths:
        sequence = count()
        weighted = algorithm in ("UCS", "A*")
        frontier = deque()
        heap = []
        initial = (start, (), (start,), 0)
        if weighted:
            heappush(heap, (0, next(sequence), initial))
        else:
            frontier.append(initial)
        best = {start: 0}
        generated += 1
        while heap or frontier:
            peak_frontier = max(peak_frontier, len(heap) + len(frontier))
            if len(trace) >= budget:
                limited = True
                break
            if weighted:
                _, _, entry = heappop(heap)
            elif algorithm == "BFS":
                entry = frontier.popleft()
            else:
                entry = frontier.pop()
            state, actions, path, cost = entry
            if weighted and cost != best[state]:
                continue
            depth = len(actions)
            h = heuristic(state) if algorithm == "A*" else 0
            if weighted:
                valid_entries = (item for item in heap if item[2][3] == best[item[2][0]])
                pending = [entry for _, _, entry in nsmallest(30, valid_entries)]
            else:
                pending = list(frontier if algorithm == "BFS" else reversed(frontier))[:30]
            pending_details = []
            for pending_state, _, _, pending_cost in pending:
                estimate = heuristic(pending_state) if algorithm == "A*" else 0
                pending_details.append(
                    {
                        "state": pending_state,
                        "g": pending_cost,
                        "h": estimate,
                        "f": pending_cost + estimate,
                    }
                )
            trace.append(
                dict(
                    state=state,
                    parent=path[-2] if depth else None,
                    depth=depth,
                    g=cost,
                    h=h,
                    f=cost + h,
                    frontier=[item[0] for item in pending],
                    frontier_details=pending_details,
                    path=path,
                    limit=limit,
                )
            )
            if state == goal:
                winner = entry
                break
            if limit == depth:
                continue
            edges = list(expand(state))
            if algorithm in ("DFS", "IDS"):
                edges.reverse()
            for edge in edges:
                if edge.cost < 0:
                    raise ValueError("Search edges require nonnegative costs")
                next_cost = cost + edge.cost
                if limit is not None:
                    if edge.state in path:
                        continue
                elif edge.state in best and (not weighted or best[edge.state] <= next_cost):
                    continue
                best[edge.state] = next_cost
                child = (edge.state, actions + (edge.action,), path + (edge.state,), next_cost)
                generated += 1
                if weighted:
                    estimate = heuristic(edge.state) if algorithm == "A*" else 0
                    heappush(heap, (next_cost + estimate, next(sequence), child))
                else:
                    frontier.append(child)
        if winner or limited:
            break
    return {
        "algorithm": algorithm,
        "initial": start,
        "goal": goal,
        "found": winner is not None,
        "limited": limited,
        "actions": winner[1] if winner else (),
        "path": winner[2] if winner else (),
        "cost": winner[3] if winner else None,
        "explored": len(trace),
        "generated": generated,
        "peak_frontier": peak_frontier,
        "duration_ms": round((perf_counter() - start_time) * 1000, 4),
        "trace": trace,
    }


def dependencies(graph: dict[str, list[str]], origin: str, algorithm: str = "BFS") -> dict:
    """Traverse reverse dependencies to find downstream consumers of an outage."""
    if algorithm not in ("BFS", "DFS") or origin not in graph:
        raise ValueError("Expected a known service and BFS or DFS")
    reverse = {name: [] for name in graph}
    for consumer, providers in graph.items():
        for provider in providers:
            reverse.setdefault(provider, []).append(consumer)
    work = deque([(origin, (origin,))])
    paths = {}
    while work:
        name, path = work.popleft() if algorithm == "BFS" else work.pop()
        if name in paths:
            continue
        paths[name] = path
        neighbors = sorted(reverse[name], reverse=algorithm == "DFS")
        work.extend((child, path + (child,)) for child in neighbors if child not in paths)
    return {"order": list(paths), "paths": paths}


def recovery_search(graph: dict[str, list[str]], failures: list[str], algorithm: str) -> dict:
    """A restore action requires its failed providers to have been restored first."""
    if len(set(failures)) > 12 or any(name not in graph for name in failures):
        raise ValueError("Choose up to 12 known failed services")
    initial = tuple(sorted(set(failures)))

    def expand(state: State) -> Iterable[Edge]:
        for service in state:
            if set(graph[service]).isdisjoint(state):
                target = tuple(item for item in state if item != service)
                yield Edge(target, f"Restore {service}", 2)
                if len(state) == 1:
                    yield Edge(target, f"Reconcile {service} with extra validation", 5)

    # Each restore fixes one failed service and costs at least two units.
    return search(
        algorithm, initial, (), expand, lambda state: 2 * len(state), max_depth=len(initial)
    )
