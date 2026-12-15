"""In-process agents coordinated by observation and operator events."""

from dataclasses import dataclass
from datetime import datetime
from time import perf_counter

from infra.generate import DEPENDENCIES

from . import config, expert, optimization, prolog, vision
from .kube import Kubernetes
from .recovery import Recovery
from .search import ALGORITHMS, recovery_search
from .storage import Storage, now
from .template_recovery import TemplateRecovery
from .traffic import RateBaseline, traffic_window


@dataclass
class MonitoringAgent:
    source: Kubernetes | None

    def observe(self):
        data = (
            self.source.snapshot()
            if self.source
            else dict(workloads=[], events=[], services=[], nodes=[], traffic=None)
        )
        return dict(
            **data,
            connection="live" if self.source else "disconnected",
            at=now(),
            context=config.NAMESPACE,
            thresholds=dict(cpu=config.CPU_WARNING, memory=config.MEMORY_WARNING),
        )


class IncidentDetectionAgent:
    def detect(self, snapshot):
        return expert.detect(snapshot)


class VisualIntelligenceAgent:
    def inspect(self, data, snapshot):
        return vision.analyze(data, snapshot)


class DiagnosisAgent:
    def diagnose(self, graph, facts):
        return prolog.infer(graph, facts)


class RecoveryPlanningAgent:
    def benchmark(self, graph, failures):
        return [recovery_search(graph, failures, name) for name in ALGORITHMS]


class OptimizationAgent:
    def run(self, seed, observations=None):
        workloads = (
            optimization.lab_workloads(observations)
            if observations is not None
            else optimization.WORKLOADS
        )
        nodes = optimization.NODES
        initial = (
            (0, 1, 0, 1, 2, 2, 0)
            if observations is None
            else optimization.solve(workloads, nodes, spread=True)["assignment"]
        )
        if initial is None:
            raise ValueError("No feasible starting placement for the observed workloads.")
        start = perf_counter()
        hill, moves = optimization.hill_climb(initial, workloads, nodes)
        hill_ms = (perf_counter() - start) * 1_000
        start = perf_counter()
        genetic, generations = optimization.genetic(initial, seed, workloads=workloads, nodes=nodes)
        return dict(
            initial=initial,
            input_source="Declared lab requests and observed usage"
            if observations is not None
            else "Reference workload",
            initial_usage=optimization.usage(initial, workloads, nodes),
            nodes=[node.__dict__ for node in nodes],
            workloads=[w.__dict__ for w in workloads],
            initial_cost=optimization.estimated_cost(initial, nodes),
            hill=dict(
                placement=hill,
                history=moves,
                duration_ms=hill_ms,
                cost=optimization.estimated_cost(hill, nodes),
                violations=optimization.validate(hill, workloads, nodes),
                usage=optimization.usage(hill, workloads, nodes),
            ),
            genetic=dict(
                placement=genetic,
                history=generations,
                duration_ms=(perf_counter() - start) * 1_000,
                cost=optimization.estimated_cost(genetic, nodes),
                violations=optimization.validate(genetic, workloads, nodes),
                usage=optimization.usage(genetic, workloads, nodes),
            ),
            seed=seed,
        )


class ConstraintValidationAgent:
    def solve(self, observations=None, *, single=False):
        workloads = (
            optimization.WORKLOADS
            if observations is None
            else optimization.lab_workloads(observations)
        )
        nodes = optimization.NODES[:1] if single else optimization.NODES
        return optimization.solve(workloads, nodes)


@dataclass
class RecoveryExecutionAgent:
    recovery: Recovery

    def execute(self, *args, **kwargs):
        return self.recovery.restore(*args, **kwargs)


class VerificationAgent:
    def summary(self, snapshot):
        workloads = [w for w in snapshot["workloads"] if w["baseline"] > 0]
        cpu = [w["cpu"] for w in workloads if w["cpu"] is not None]
        memory = [w["memory"] for w in workloads if w["memory"] is not None]
        ready = sum(w["ready"] for w in workloads)
        desired = sum(w["baseline"] for w in workloads)
        return dict(
            healthy=sum(w["health"] == "healthy" for w in workloads),
            total=len(workloads),
            ready=ready,
            baseline=desired,
            availability=round(ready / desired * 100, 1) if desired else None,
            cpu=round(sum(cpu), 1) if cpu else None,
            memory=round(sum(memory), 1) if memory else None,
        )


class Operations:
    def __init__(self, store: Storage, kube: Kubernetes | None):
        self.store = store
        self.monitor = MonitoringAgent(kube)
        self.detection = IncidentDetectionAgent()
        self.visual = VisualIntelligenceAgent()
        self.diagnosis = DiagnosisAgent()
        self.planner = RecoveryPlanningAgent()
        self.optimization = OptimizationAgent()
        self.constraints = ConstraintValidationAgent()
        self.recovery = Recovery(store, kube)
        self.templates = TemplateRecovery(self.recovery)
        self.execution = RecoveryExecutionAgent(self.recovery)
        self.verification = VerificationAgent()
        self.snapshot = self.monitor.observe() if kube is None else None
        self.previous_traffic = None
        self.traffic_baseline = RateBaseline()
        self.active = {}
        for item in reversed(store.recent("incident", 100)):
            if item["state"] == "resolved":
                self.active.pop(item["target"], None)
            else:
                self.active[item["target"]] = item

    def poll(self):
        try:
            snapshot = self.monitor.observe()
        except Exception:
            snapshot = MonitoringAgent(None).observe()
            snapshot["connection"] = "error"
        traffic = snapshot["traffic"]
        observed_at = datetime.fromisoformat(snapshot["at"])
        previous = self.previous_traffic
        self.previous_traffic = (traffic, observed_at) if traffic is not None else None
        if traffic is not None and previous is not None:
            last_traffic, last_at = previous
            window = traffic_window(last_traffic, traffic, (observed_at - last_at).total_seconds())
            if window:
                snapshot["traffic_delta"] = window | self.traffic_baseline.observe(
                    window["requests_per_second"], window["requests"]
                )
        summary = self.verification.summary(snapshot)
        incidents = self.detection.detect(snapshot)
        if snapshot["connection"] == "live":
            current = {}
            for incident in incidents:
                key = incident["id"]
                incident.update(
                    opened=self.active.get(key, {}).get("opened", snapshot["at"]), state="active"
                )
                if key not in self.active:
                    start = next(
                        (
                            row
                            for row in self.store.recent("audit", 30)
                            if row.get("target") == key
                            and row.get("source") == "chaos"
                            and row.get("status") == "applied"
                        ),
                        None,
                    )
                    if start is not None:
                        seconds = (
                            datetime.fromisoformat(snapshot["at"])
                            - datetime.fromisoformat(start["recorded_at"])
                        ).total_seconds()
                        if 0 <= seconds <= 90:
                            incident["seconds_to_detect"] = round(seconds, 3)
                    self.store.add("incident", incident)
                elif "seconds_to_detect" in self.active[key]:
                    incident["seconds_to_detect"] = self.active[key]["seconds_to_detect"]
                current[key] = incident
            for target in self.active.keys() - current.keys():
                self.store.add(
                    "incident",
                    {**self.active[target], "state": "resolved", "resolved": snapshot["at"]},
                )
            self.active = current
            self.store.add("metric", {**summary, **snapshot.get("traffic_delta", {})})
        self.snapshot = {
            **snapshot,
            "summary": summary,
            "incidents": list(self.active.values()),
            "history": list(reversed(self.store.recent("metric", 60))),
        }
        return self.snapshot

    def graph(self):
        return expert.impact_graph((self.snapshot or {}).get("workloads", [])) or DEPENDENCIES
