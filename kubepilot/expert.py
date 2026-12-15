"""Evidence rules with independently executable forward and backward chaining."""

from dataclasses import dataclass

from .search import dependencies


@dataclass(frozen=True)
class Rule:
    name: str
    requires: frozenset[str]
    conclusion: str
    recommendation: str


RULES = (
    Rule(
        "R7",
        frozenset({"CreateContainerConfigError"}),
        "container_configuration_unavailable",
        "Inspect the workload's configuration references and restore the declared baseline.",
    ),
    Rule(
        "R8",
        frozenset({"Unschedulable"}),
        "scheduling_constraints_unmet",
        "Compare pod requests with allocatable node capacity and review scheduling events.",
    ),
    Rule(
        "R9",
        frozenset({"traffic_volume_anomaly"}),
        "elevated_request_volume",
        "Inspect gateway traffic and compare against recent request counts.",
    ),
    Rule(
        "R1",
        frozenset({"CrashLoopBackOff"}),
        "repeated_start_failure",
        "Review previous application logs and deployment configuration.",
    ),
    Rule(
        "R2",
        frozenset({"OOMKilled"}),
        "credible_memory_exhaustion",
        "Compare memory limits with recent measured usage.",
    ),
    Rule(
        "R3",
        frozenset({"ImagePullBackOff"}),
        "suspected_image_fetch_failure",
        "Verify the configured image and registry access.",
    ),
    Rule(
        "R4",
        frozenset({"replica_shortfall", "scaled_below_baseline"}),
        "replica_configuration",
        "Compare desired replicas with the declared lab baseline.",
    ),
    Rule(
        "R5",
        frozenset({"replica_configuration", "lab_target"}),
        "candidate_lab_recovery",
        "Validate a scale-to-baseline recovery against live Kubernetes evidence.",
    ),
    Rule(
        "R6",
        frozenset({"dependency_unavailable"}),
        "credible_dependency_outage",
        "Check the provider before restoring downstream consumers.",
    ),
)


def forward(facts: set[str]):
    memory = set(facts)
    steps = []
    while True:
        applied = False
        for rule in RULES:
            if rule.conclusion not in memory and rule.requires <= memory:
                memory.add(rule.conclusion)
                steps.append(
                    {
                        "rule": rule.name,
                        "requires": sorted(rule.requires),
                        "conclusion": rule.conclusion,
                        "recommendation": rule.recommendation,
                    }
                )
                applied = True
        if not applied:
            return steps


def backward(goal: str, facts: set[str], seen=frozenset()):
    if goal in facts:
        return {"goal": goal, "proven": True, "source": "observation", "children": []}
    rule = next((r for r in RULES if r.conclusion == goal), None)
    if rule is None or goal in seen:
        return {"goal": goal, "proven": False, "source": "missing evidence", "children": []}
    children = [backward(fact, facts, seen | {goal}) for fact in sorted(rule.requires)]
    return {
        "goal": goal,
        "proven": all(child["proven"] for child in children),
        "source": rule.name,
        "children": children,
    }


def impact_graph(workloads):
    return {w["name"]: w["depends_on"] for w in workloads}


def detect(snapshot):
    graph = impact_graph(snapshot["workloads"])
    unavailable = {w["name"] for w in snapshot["workloads"] if w["health"] == "critical"}
    incidents = []
    for workload in snapshot["workloads"]:
        name = workload["name"]
        facts = set(workload["reasons"])
        if facts & {"ErrImagePull", "ErrImageNeverPull", "InvalidImageName"}:
            facts.add("ImagePullBackOff")
        if workload["ready"] < workload["baseline"]:
            facts.add("replica_shortfall")
        if workload["replicas"] < workload["baseline"]:
            facts.add("scaled_below_baseline")
        if set(graph[name]) & unavailable:
            facts.add("dependency_unavailable")
        if (workload["cpu_percent"] or 0) >= snapshot["thresholds"]["cpu"]:
            facts.add("cpu_overload")
        if (workload["memory_percent"] or 0) >= snapshot["thresholds"]["memory"]:
            facts.add("memory_pressure")
        if (
            name == "gateway"
            and ((snapshot.get("traffic_delta") or {}).get("error_rate") or 0) >= 10
        ):
            facts.add("traffic_error_anomaly")
        if name == "gateway" and (snapshot.get("traffic_delta") or {}).get(
            "traffic_volume_anomaly"
        ):
            facts.add("traffic_volume_anomaly")
        if facts:
            relevant = facts & {
                "replica_shortfall",
                "CrashLoopBackOff",
                "OOMKilled",
                "ImagePullBackOff",
                "dependency_unavailable",
                "cpu_overload",
                "memory_pressure",
                "traffic_error_anomaly",
                "traffic_volume_anomaly",
                "CreateContainerConfigError",
                "Unschedulable",
            }
            if relevant:
                if name in ("payment", "redis"):
                    facts.add("lab_target")
                incidents.append(
                    dict(
                        id=name,
                        target=name,
                        evidence=sorted(facts),
                        severity="critical" if name in unavailable else "warning",
                        impact=dependencies(graph, name)["order"],
                        hypotheses=forward(facts),
                        proof=backward("candidate_lab_recovery", facts),
                    )
                )
    return incidents
