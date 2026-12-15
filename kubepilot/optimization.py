"""Resource placement constraints and deterministic optimization experiments."""

from collections import Counter
from dataclasses import dataclass
from random import Random

Placement = tuple[int, ...]


@dataclass(frozen=True)
class Node:
    name: str
    cpu: int
    memory: int
    hourly: float


@dataclass(frozen=True)
class Workload:
    name: str
    cpu: int
    memory: int
    allowed: tuple[int, ...] = ()
    minimum_replicas: int = 1


NODES = (
    Node("worker-a", 1000, 1024, 0.06),
    Node("worker-b", 1400, 1600, 0.09),
    Node("worker-c", 2000, 2048, 0.12),
)
WORKLOADS = (
    Workload("gateway", 350, 260, minimum_replicas=2),
    Workload("gateway", 350, 260, minimum_replicas=2),
    Workload("cart", 250, 220),
    Workload("redis", 250, 390, (0, 1)),
    Workload("checkout", 450, 360),
    Workload("payment", 300, 220),
    Workload("product", 210, 210),
)


def domains(workloads: tuple[Workload, ...], nodes: tuple[Node, ...]) -> list[tuple[int, ...]]:
    return [
        tuple(
            i
            for i, node in enumerate(nodes)
            if (not w.allowed or i in w.allowed) and w.cpu <= node.cpu and w.memory <= node.memory
        )
        for w in workloads
    ]


def validate(placement: Placement, workloads=WORKLOADS, nodes=NODES) -> list[str]:
    if len(placement) != len(workloads):
        return ["Every workload replica needs an assignment."]
    violations = []
    counts = Counter(w.name for w in workloads)
    for name, minimum in {(w.name, w.minimum_replicas) for w in workloads}:
        if counts[name] < minimum:
            violations.append(f"{name} requires {minimum} replicas.")
    for workload, selected, options in zip(
        workloads, placement, domains(workloads, nodes), strict=True
    ):
        if selected not in options:
            violations.append(f"{workload.name} cannot use node index {selected}.")
    for i, node in enumerate(nodes):
        assigned = [w for w, selected in zip(workloads, placement, strict=True) if selected == i]
        if sum(w.cpu for w in assigned) > node.cpu:
            violations.append(f"{node.name} exceeds CPU capacity.")
        if sum(w.memory for w in assigned) > node.memory:
            violations.append(f"{node.name} exceeds memory capacity.")
        duplicate = Counter(w.name for w in assigned if w.minimum_replicas > 1)
        if any(amount > 1 for amount in duplicate.values()):
            violations.append(f"{node.name} violates replica anti-affinity.")
    return violations


def solve(workloads=WORKLOADS, nodes=NODES) -> dict:
    """Use MRV to choose the next variable and forward-check remaining domains."""
    trace = []
    options = dict(enumerate(domains(workloads, nodes)))
    assignment = {}

    def fits(variable: int, index: int) -> bool:
        w = workloads[variable]
        colocated = [workloads[v] for v, n in assignment.items() if n == index]
        return (
            w.cpu + sum(item.cpu for item in colocated) <= nodes[index].cpu
            and w.memory + sum(item.memory for item in colocated) <= nodes[index].memory
            and not any(
                item.name == w.name and max(item.minimum_replicas, w.minimum_replicas) > 1
                for item in colocated
            )
        )

    def backtrack(remaining: dict[int, tuple[int, ...]]) -> Placement | None:
        if not remaining:
            placement = tuple(assignment[i] for i in range(len(workloads)))
            return placement if not validate(placement, workloads, nodes) else None
        variable = min(remaining, key=lambda index: len(remaining[index]))
        for selected in remaining[variable]:
            assignment[variable] = selected
            pruned = {
                i: tuple(n for n in values if fits(i, n))
                for i, values in remaining.items()
                if i != variable
            }
            trace.append(
                {
                    "workload": workloads[variable].name,
                    "node": nodes[selected].name,
                    "remaining": {str(i): list(values) for i, values in pruned.items()},
                }
            )
            if all(pruned.values()) and (result := backtrack(pruned)) is not None:
                return result
            del assignment[variable]
        return None

    result = backtrack(options)
    return {"assignment": result, "domains": options, "trace": trace}


def estimated_cost(placement: Placement) -> float:
    return round(sum(NODES[i].hourly for i in set(placement)), 4)


def fitness(placement: Placement) -> float:
    violations = validate(placement)
    if violations:
        return -100.0 * len(violations)
    return round(1.0 - estimated_cost(placement), 4)


def hill_climb(initial: Placement) -> tuple[Placement, list[dict]]:
    if validate(initial):
        raise ValueError("Initial placement violates constraints")
    current = initial
    history = []
    options = domains(WORKLOADS, NODES)
    for step in range(61):
        neighbors = [
            current[:i] + (node,) + current[i + 1 :]
            for i, values in enumerate(options)
            for node in values
            if current[i] != node
        ]
        scores = sorted(((fitness(candidate), candidate) for candidate in neighbors), reverse=True)
        winner = scores[0] if scores and scores[0][0] > fitness(current) else None
        history.append(
            dict(
                step=step,
                placement=current,
                fitness=fitness(current),
                accepted=winner[1] if winner else None,
                neighbors=scores,
            )
        )
        if winner is None:
            break
        current = winner[1]
    return current, history


def genetic(initial: Placement, seed: int, generations: int = 36) -> tuple[Placement, list[dict]]:
    if validate(initial) or generations < 1:
        raise ValueError("Invalid initial placement or generation count")
    rng = Random(seed)
    options = domains(WORKLOADS, NODES)
    population = [initial] + [tuple(rng.choice(values) for values in options) for _ in range(23)]
    history = []
    for generation in range(generations + 1):
        ranked = sorted(population, key=fitness, reverse=True)
        scores = [fitness(candidate) for candidate in ranked]
        history.append(
            dict(
                step=generation,
                placement=ranked[0],
                fitness=scores[0],
                average=round(sum(scores) / len(scores), 4),
                population=scores,
            )
        )
        if generation == generations:
            return ranked[0], history
        # Preserve the best two and fill the remaining slots with tournament offspring.
        population = ranked[:2]
        while len(population) < len(ranked):
            left = max(rng.sample(ranked, 3), key=fitness)
            right = max(rng.sample(ranked, 3), key=fitness)
            split = rng.randrange(1, len(options))
            child = left[:split] + right[split:]
            population.append(
                tuple(
                    rng.choice(options[i]) if rng.random() < 0.12 else gene
                    for i, gene in enumerate(child)
                )
            )
    raise AssertionError("Generation loop did not terminate")
