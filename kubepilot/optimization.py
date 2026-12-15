"""Resource placement constraints and deterministic optimization experiments."""

from collections import Counter
from dataclasses import dataclass
from math import ceil
from random import Random

from kubernetes.utils.quantity import parse_quantity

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


def solve(workloads=WORKLOADS, nodes=NODES, *, spread=False) -> dict:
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
        values = remaining[variable]
        if spread:
            counts = Counter(assignment.values())
            values = sorted(values, key=lambda node: (counts[node], node))
        for selected in values:
            assignment[variable] = selected
            pruned = {
                i: tuple(n for n in values if fits(i, n))
                for i, values in remaining.items()
                if i != variable
            }
            row = {
                "workload": workloads[variable].name,
                "variable": variable,
                "node": nodes[selected].name,
                "assignment": {str(i): nodes[n].name for i, n in assignment.items()},
                "remaining": {str(i): list(values) for i, values in pruned.items()},
                "rejected": [str(i) for i, values in pruned.items() if not values],
                "decision": "",
            }
            if len(trace) < 100:
                trace.append(row)
            if all(pruned.values()) and (result := backtrack(pruned)) is not None:
                row["decision"] = "Accepted"
                return result
            row["decision"] = "Rejected: empty domain" if row["rejected"] else "Backtracked"
            del assignment[variable]
        return None

    result = backtrack(options)
    variables = [
        {
            "index": i,
            "workload": item.name,
            "cpu": item.cpu,
            "memory": item.memory,
            "domain": [nodes[node].name for node in options[i]],
            "assigned": nodes[result[i]].name if result is not None else None,
        }
        for i, item in enumerate(workloads)
    ]
    return {
        "assignment": result,
        "domains": options,
        "trace": trace,
        "variables": variables,
        "constraints": [
            "CPU capacity",
            "Memory capacity",
            "Minimum replicas",
            "Replica anti-affinity",
            "Allowed workers",
        ],
    }


def lab_workloads(rows):
    """Build simulated replica demands from declared requests and observed headroom."""
    workloads = []
    for row in rows:
        replicas = row["baseline"]
        if replicas <= 0:
            continue
        if replicas > 8 or len(workloads) + replicas > 20:
            raise ValueError("Observed placement is limited to 20 sandbox replicas.")
        requests = [container["requests"] for container in row["containers"]]
        cpu = sum(parse_quantity(item.get("cpu", "0")) * 1000 for item in requests)
        memory = sum(parse_quantity(item.get("memory", "0")) for item in requests) / 1048576
        ready = max(1, row["ready"])
        cpu = ceil(max(cpu, (row.get("cpu") or 0) / ready * 1.25))
        memory = ceil(max(memory, (row.get("memory") or 0) / ready * 1.25))
        if not cpu or not memory:
            raise ValueError(f"Resource demand unavailable for {row['name']}.")
        allowed = (0, 1) if row["name"] == "redis" else ()
        workloads.extend(
            Workload(row["name"], cpu, memory, allowed, replicas) for _ in range(replicas)
        )
    if not workloads:
        raise ValueError("Live workload requests are unavailable.")
    return tuple(workloads)


def usage(placement, workloads=WORKLOADS, nodes=NODES):
    return [
        {
            "node": node.name,
            "cpu": sum(
                w.cpu for w, selected in zip(workloads, placement, strict=True) if selected == index
            ),
            "memory": sum(
                w.memory
                for w, selected in zip(workloads, placement, strict=True)
                if selected == index
            ),
            "cpu_capacity": node.cpu,
            "memory_capacity": node.memory,
        }
        for index, node in enumerate(nodes)
    ]


def estimated_cost(placement: Placement, nodes=NODES) -> float:
    return round(sum(nodes[i].hourly for i in set(placement)), 4)


def fitness(placement: Placement, workloads=WORKLOADS, nodes=NODES) -> float:
    violations = validate(placement, workloads, nodes)
    if violations:
        return -100.0 * len(violations)
    peak = max(
        (
            max(row["cpu"] / row["cpu_capacity"], row["memory"] / row["memory_capacity"])
            for row in usage(placement, workloads, nodes)
        ),
        default=0.0,
    )
    return round(1.0 - estimated_cost(placement, nodes) - 0.04 * peak, 6)


def hill_climb(
    initial: Placement, workloads=WORKLOADS, nodes=NODES
) -> tuple[Placement, list[dict]]:
    if validate(initial, workloads, nodes):
        raise ValueError("Initial placement violates constraints")
    current = initial
    history = []
    options = domains(workloads, nodes)
    for step in range(61):
        neighbors = [
            current[:i] + (node,) + current[i + 1 :]
            for i, values in enumerate(options)
            for node in values
            if current[i] != node
        ]
        scores = sorted(
            ((fitness(candidate, workloads, nodes), candidate) for candidate in neighbors),
            reverse=True,
        )
        winner = scores[0] if scores and scores[0][0] > fitness(current, workloads, nodes) else None
        history.append(
            dict(
                step=step,
                placement=current,
                fitness=fitness(current, workloads, nodes),
                accepted=winner[1] if winner else None,
                neighbors=scores,
            )
        )
        if winner is None:
            break
        current = winner[1]
    return current, history


def genetic(
    initial: Placement, seed: int, generations: int = 36, workloads=WORKLOADS, nodes=NODES
) -> tuple[Placement, list[dict]]:
    if validate(initial, workloads, nodes) or generations < 1 or not initial:
        raise ValueError("Invalid initial placement or generation count")
    rng = Random(seed)

    def score(candidate):
        return fitness(candidate, workloads, nodes)

    options = domains(workloads, nodes)
    population = [initial] + [tuple(rng.choice(values) for values in options) for _ in range(23)]
    history = []
    for generation in range(generations + 1):
        ranked = sorted(population, key=score, reverse=True)
        scores = [score(candidate) for candidate in ranked]
        feasible = [number for number in scores if number >= 0]
        history.append(
            dict(
                feasible_share=len(feasible) / len(ranked),
                feasible_average=round(sum(feasible) / len(feasible), 5) if feasible else None,
                step=generation,
                placement=ranked[0],
                fitness=scores[0],
                average=round(sum(scores) / len(scores), 4),
                population=scores,
                chromosomes=ranked,
            )
        )
        if generation == generations:
            return ranked[0], history
        # Preserve the best two and fill the remaining slots with tournament offspring.
        population = ranked[:2]
        while len(population) < len(ranked):
            contenders = (rng.sample(ranked, 3), rng.sample(ranked, 3))
            left, right = (max(group, key=score) for group in contenders)
            split = rng.randrange(1, len(options)) if len(options) > 1 else 1
            child = left[:split] + right[split:]
            offspring = tuple(
                rng.choice(options[i]) if rng.random() < 0.12 else gene
                for i, gene in enumerate(child)
            )
            if len(population) == 2:
                history[-1]["reproduction"] = {
                    "parents": [left, right],
                    "tournament_scores": [
                        [score(candidate) for candidate in group] for group in contenders
                    ],
                    "split": split,
                    "crossover": child,
                    "offspring": offspring,
                    "mutations": [
                        {"gene": index, "before": before, "after": after}
                        for index, (before, after) in enumerate(zip(child, offspring, strict=True))
                        if before != after
                    ],
                    "elites": ranked[:2],
                    "offspring_fitness": score(offspring),
                }
            population.append(offspring)
    raise AssertionError("Generation loop did not terminate")
